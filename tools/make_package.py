#!/usr/bin/env python3
"""Make the upload-ready video for each incident of a director run (milestone M3).

Usage: python3 tools/make_package.py <incidents.json> <director.jsonl> [-o <out_root>] [--lfm-plus] [--log <race log>]

incidents.json comes from tools/find_incidents.py, director.jsonl is the director's log of the replay run
that recorded those incidents (app/CrashReport/director.lua with [OBS] record = true). Per incident it copies
the OBS recording to <out_root>/<date>_<track>_<session>/<server> - <reporter> vs <first car hit> - Lap N.mp4,
named for the upload (D23), and writes the report data the validator checks (report.json, LFM rules) to
<director folder>/reports/, out of the user's way. out_root defaults to the app's output_dir.

The report data stays factual: it names who was involved and leaves the choice of opponent, category, reason
and the message to the reporter (D21). It never submits anything.
Exit code 0 = every video valid, 1 = a video has problems, 2 = bad usage.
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


def display(driver: str) -> str:
    """'#11 | Sam Example' -> '#11 Sam Example'"""
    return re.sub(r"\s*\|\s*", " ", driver).strip()


def file_safe(text: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "-", text).strip(" .-") or "unknown"


def server_id(server_name: str) -> str:
    """'lowfuelmotorsport.com | 346028|1' -> '346028-1'; the LFM server name's last part."""
    last = server_name.split(" | ")[-1].strip() if server_name else ""
    return file_safe(last) if last else ""


def race_id(server_name: str) -> str:
    """'lowfuelmotorsport.com | 346028|1' -> '346028': LFM's race id, without the split (A21); '' if none."""
    first = server_name.split(" | ")[-1].split("|")[0].strip() if "lowfuelmotorsport" in (server_name or "") else ""
    return first if first.isdigit() else ""


def clock(seconds: float) -> str:
    m, s = divmod(seconds, 60)
    return f"{int(m)}:{s:04.1f}"


def build(incidents_path: Path, director_path: Path, out_root: Path | None, lfm_plus: bool,
          log_override: Path | None = None, only: list[int] | None = None) -> list[tuple[Path, list[str], str]]:
    """Name the videos of a replay run and write their report data. only: the incident ids (1..) the run
    played, in order (D43); the others keep their videos and report data. Names are worked out over every
    incident, so a name that occurs twice keeps its number."""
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
    data_dir = director_path.resolve().parent / "reports"
    server = server_id(header.get("server_name", "")) or header["track_id"]
    frame_ms = header.get("replay_frame_ms", 15)

    results, used = [], set()
    for n, inc in enumerate(incidents["incidents"], start=1):
        run = runs.get(n)
        others = [o["car_index"] for o in inc["other_cars"]]
        lap = inc["lap"] + 1  # the log counts completed laps; LFM's form counts from lap 1 (A19)
        name = file_safe(f"{server} - {display(names[player])} vs {display(names[others[0]])} - Lap {lap}")
        video_path = race_dir / f"{name}.mp4"
        k = 2
        while str(video_path) in used:  # same names twice in one race: number them
            video_path, k = race_dir / f"{name} ({k}).mp4", k + 1
        used.add(str(video_path))
        if only is not None:
            if n not in only:
                continue
            run = runs.get(only.index(n) + 1)  # the director numbers the incidents it played 1..
        played_as = only.index(n) + 1 if only is not None else n  # in the director log and its shots' names

        video_file, duration, perspectives = None, None, []
        recorded = Path(run["video"]) if run and run["video"] else None
        if recorded and recorded.is_file():  # move, so no second copy stays in the OBS folder
            race_dir.mkdir(parents=True, exist_ok=True)
            if video_path.exists():
                video_path.unlink()
            shutil.move(str(recorded), video_path)
        if recorded and video_path.is_file():  # also when built again after the move
            video_file = str(video_path)
            duration = round(validate_package.mp4_duration(video_path), 1)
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
        other_names = [display(names[c]) for c in others]  # "#11 Sam Example" (the log has "#11 | Sam Example")
        comment = f"Lap {lap}: contact between my car and {other_names[0]}."
        if len(other_names) > 1:
            comment += " Also involved: " + ", ".join(other_names[1:]) + "."
        report = {
            "schema_version": 1,
            "race": {"track": header.get("track_name") or header["track_id"], "session_type": session,
                     "session_start_iso": header["started_iso"], "server_id": server, "log": incidents.get("log")},
            "report_deadline_iso": deadline.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "lfm_plus": lfm_plus,
            "incident": {
                "id": n, "lap": lap, "turn": None, "category": category, "reason": None,
                "session_time_s": round(inc["session_time_s"], 1),
                "replay_time_s": round(inc["replay_frame"] * frame_ms / 1000, 1),
                "drivers": drivers,
            },
            "video": {"file": video_file or "", "duration_s": duration, "perspectives": perspectives,
                      "director_run": director_path.stem, "director_incident": played_as},
            "comment_draft": comment,
        }
        data_dir.mkdir(parents=True, exist_ok=True)
        data_path = data_dir / f"{video_path.stem}.json"  # with its (2) when the name occurs twice
        data_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        summary = (f"Lap {lap}, session time {clock(inc['session_time_s'])}; involved: "
                   + ", ".join(display(o) for o in other_names)
                   + f"; report by {deadline:%Y-%m-%d %H:%M} UTC")
        results.append((video_path, validate_package.validate(data_path), summary))
    return results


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
    for video, problems, summary in build(args.incidents, args.director, args.out, args.lfm_plus, args.log):
        print(("OK       " if not problems else "INVALID  ") + str(video))
        print("         " + summary)
        for p in problems:
            print("   -", p)
        ok = ok and not problems
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
