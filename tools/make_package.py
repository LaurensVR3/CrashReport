#!/usr/bin/env python3
"""Build one LFM report package per incident from a director run (milestone M3).

Usage: python3 tools/make_package.py <incidents.json> <director.jsonl> [-o <out_root>] [--lfm-plus] [--log <race log>]

incidents.json comes from tools/find_incidents.py, director.jsonl is the director's log of the replay run
that recorded those incidents (app/CrashReport/director.lua with [OBS] record = true). Per incident it writes
<out_root>/<date>_<track>_<session>/incident-NN_lap-N_<reporter>-vs-<other>/ with incident.mp4 (a copy of
the OBS recording), report.json and report.md, then runs tools/validate_package.py on it.
out_root defaults to the folder above the director log's folder (the app's output_dir).

The report stays factual: it names who was involved and leaves the choice of opponent, category, reason
and the wording of the message to the reporter (D21). It never submits anything.
Exit code 0 = every package valid, 1 = a package has problems, 2 = bad usage.
"""
import argparse
import json
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_package  # noqa: E402

SESSION_NAMES = {1: "practice", 2: "qualify", 3: "race"}  # AC session types
VIEW_TYPES = {"chase": "chase_far", "cockpit": "cockpit", "top": "free_cam"}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def session_header(log: Path) -> dict:
    with log.open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row.get("type") == "session":
                return row
    raise ValueError(f"no session line in {log}")


def director_runs(lines: list[dict]) -> dict[int, dict]:
    """Group the director log by incident number: cars, recording, and the time span of each view."""
    runs: dict[int, dict] = {}
    run = None
    for row in lines:
        kind = row.get("type")
        if kind == "incident":
            run = runs[row["incident"]] = {"incident": row, "steps": [], "rec_start": None, "video": None}
        elif run is None:
            continue
        elif kind == "recording_started" and row.get("ok"):
            run["rec_start"] = row["clock_s"]
        elif kind == "step":
            run["steps"].append({"car": row["car"], "view": row["view"], "start": row["clock_s"], "end": None})
        elif kind == "step_end" and run["steps"]:
            run["steps"][-1]["end"] = row["clock_s"]
        elif kind == "recording_stopped" and row.get("ok"):
            run["video"] = row.get("output_path")
    return runs


def safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-") or "unknown"


def clock(seconds: float) -> str:
    m, s = divmod(seconds, 60)
    return f"{int(m)}:{s:04.1f}"


def build(incidents_path: Path, director_path: Path, out_root: Path | None, lfm_plus: bool,
          log_override: Path | None = None) -> list[tuple[Path, list[str]]]:
    incidents = json.loads(incidents_path.read_text(encoding="utf-8"))
    header = session_header(log_override or Path(incidents["log"]))
    names = {c["car_index"]: c["driver"] for c in header["cars"]}
    player = incidents["player_car_index"]
    runs = director_runs(read_jsonl(director_path))
    if out_root is None:
        out_root = director_path.resolve().parent.parent

    started = datetime.fromisoformat(header["started_iso"].replace("Z", "+00:00"))
    deadline = started + timedelta(hours=72 if lfm_plus else 48)  # R17
    session = SESSION_NAMES.get(header.get("session_type"), f"session{header.get('session_type')}")
    race_dir = out_root / f"{started.astimezone(timezone.utc):%Y-%m-%d}_{header['track_id']}_{session}"
    frame_ms = header.get("replay_frame_ms", 15)

    results = []
    for n, inc in enumerate(incidents["incidents"], start=1):
        run = runs.get(n)
        others = [o["car_index"] for o in inc["other_cars"]]
        lap = inc["lap"] + 1  # the log counts completed laps; LFM's form counts from lap 1 (A19)
        folder = race_dir / f"incident-{n:02d}_lap-{lap}_{safe(names[player])}-vs-{safe(names[others[0]])}"
        folder.mkdir(parents=True, exist_ok=True)

        video_file, duration, perspectives = None, None, []
        if run and run["video"] and Path(run["video"]).is_file():
            video_file = "incident.mp4"
            shutil.copyfile(run["video"], folder / video_file)
            duration = round(validate_package.mp4_duration(folder / video_file), 1)
            t0 = run["rec_start"]
            # Realtime standings, HUD and pedals are on screen for the whole video (D18).
            perspectives.append({"type": "standings", "start_s": 0, "end_s": duration})
            for st in run["steps"]:
                if st["end"] is None:
                    continue
                perspectives.append({"type": VIEW_TYPES[st["view"]], "car_index": st["car"],
                                     "start_s": round(st["start"] - t0, 1), "end_s": round(st["end"] - t0, 1)})

        drivers = [{"name": names[player], "car_index": player, "role": "reporter"}]
        drivers += [{"name": names[c], "car_index": c, "role": "involved"} for c in others]
        category = "Causing a collision in Lap 1" if lap == 1 else "Causing a collision"
        other_names = [names[c] for c in others]
        comment = f"Lap {lap}: contact between my car and {other_names[0]}."
        if len(other_names) > 1:
            comment += " Also involved: " + ", ".join(other_names[1:]) + "."
        report = {
            "schema_version": 1,
            "race": {"track": header.get("track_name") or header["track_id"], "session_type": session,
                     "session_start_iso": header["started_iso"]},
            "report_deadline_iso": deadline.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "lfm_plus": lfm_plus,
            "incident": {
                "id": n, "lap": lap, "turn": None, "category": category, "reason": None,
                "session_time_s": round(inc["session_time_s"], 1),
                "replay_time_s": round(inc["replay_frame"] * frame_ms / 1000, 1),
                "drivers": drivers,
            },
            "video": {"file": video_file or "", "duration_s": duration, "perspectives": perspectives},
            "comment_draft": comment,
        }
        (folder / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        (folder / "report.md").write_text(report_md(report, other_names), encoding="utf-8")
        results.append((folder, validate_package.validate(folder)))
    return results


def report_md(r: dict, other_names: list[str]) -> str:
    inc, video = r["incident"], r["video"]
    lines = [
        f"# Incident {inc['id']}: {r['race']['track']}, {r['race']['session_type']}",
        "",
        "Fields in the order of LFM's report form. Nothing is submitted; copy each field across.",
        "",
        f"- **Lap:** {inc['lap']}",
        "- **Turn:** unknown, fill in (LFM's turn number)",
        "- **Report Opponent:** your choice, one of: " + "; ".join(f"`{n}`" for n in other_names),
        f"- **Reporting Category:** your choice (by lap: {inc['category']})",
        "- **Reporting Reason:** your choice",
        f"- **Video:** `{video['file']}` ({video['duration_s']} s): upload, or host unlisted on YouTube/Streamable and paste the link"
        if video["file"] else "- **Video:** MISSING: the recording failed; see the director log",
        f"- **Message:** {r['comment_draft']} (edit: brief, objective, from your point of view)",
        "- **Confirmation:** tick it only after watching the video and checking the guideline",
        "",
        f"Session time {clock(inc['session_time_s'])}, replay time {clock(inc['replay_time_s'])}. "
        f"Report deadline: {r['report_deadline_iso']} (UTC).",
        "",
        "## Views in the video",
    ]
    for p in video["perspectives"]:
        car = f" car {p['car_index']}" if "car_index" in p else ""
        lines.append(f"- {p['start_s']}-{p['end_s']} s: {p['type']}{car}")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("incidents", type=Path)
    ap.add_argument("director", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--lfm-plus", action="store_true")
    ap.add_argument("--log", type=Path, help="race log, if not at the path incidents.json names")
    args = ap.parse_args(argv[1:])
    if not args.incidents.is_file() or not args.director.is_file():
        ap.print_usage()
        return 2
    ok = True
    for folder, problems in build(args.incidents, args.director, args.out, args.lfm_plus, args.log):
        print(("OK       " if not problems else "INVALID  ") + str(folder))
        for p in problems:
            print("   -", p)
        ok = ok and not problems
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
