#!/usr/bin/env python3
"""Summarise an M0 race log (JSON Lines from app/CrashReport) so it can be checked without reading it.

Usage: python3 tools/log_summary.py <log.jsonl>

Prints the session header, line counts, sampling rate and gaps, whether the replay
frame counter moved (A12), and every contact and pit/connection event.
Exit code 0 = read fine, 1 = problems found (bad lines, no header), 2 = bad usage.
"""
import json
import sys
from collections import Counter
from pathlib import Path

GAP_WARN_S = 1.0  # a sample gap longer than this is listed


def st(v) -> str:
    """Session time as text. Before the session starts AC reports about -1.8e308 ms (seen 2026-12-11)."""
    return "pre-start" if v < -1e9 else f"{v:.1f}s"


def other_car(v):
    """collided_with is 0 for the track, otherwise the other car's index + 1 (seen 2026-12-11, A6)."""
    return "track" if not v else f"car {v - 1}"


def read_lines(path: Path):
    """Yield (line_number, object or None). None marks a line that is not valid JSON."""
    with path.open(encoding="utf-8") as f:
        for n, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                yield n, json.loads(raw)
            except json.JSONDecodeError:
                yield n, None


def summarise(path: Path) -> tuple[list[str], list[str]]:
    out: list[str] = []
    problems: list[str] = []
    counts: Counter = Counter()
    events: Counter = Counter()
    header = None
    drivers: dict[int, str] = {}
    sample_times: list[float] = []
    cars_per_sample: list[int] = []
    first = last = None
    contacts: list[dict] = []
    notable: list[dict] = []
    errors: list[dict] = []

    for n, line in read_lines(path):
        if line is None:
            problems.append(f"line {n}: not valid JSON")
            continue
        kind = line.get("type")
        counts[kind] += 1
        if first is None:
            first = line
        last = line
        if kind == "session":
            if header is None:
                header = line
            for car in line.get("cars", []):
                drivers[car["car_index"]] = car.get("driver", "?")
        elif kind == "sample":
            sample_times.append(line["sim_time_s"])
            cars_per_sample.append(len(line.get("cars", [])))
        elif kind == "contact":
            contacts.append(line)
        elif kind == "event":
            events[line.get("event")] += 1
            if line.get("event") in ("connected", "disconnected", "driver_changed"):
                drivers[line["car_index"]] = line.get("driver", drivers.get(line["car_index"], "?"))
            if line.get("event") not in ("lap", "flag"):
                notable.append(line)
        elif kind == "error":
            errors.append(line)

    if header is None:
        problems.append("no session line")
    else:
        out.append(f"track: {header.get('track_id')} {header.get('track_layout', '')} ({header.get('track_name', '')})")
        out.append(f"server: {header.get('server_name', '')}  online: {header.get('is_online')}")
        out.append(f"session: index {header.get('session_index')} type {header.get('session_type')} "
                   f"name {header.get('session_name', '')}  started {header.get('started_iso')}")
        out.append(f"cars in header: {len(header.get('cars', []))}  player car index: {header.get('player_car_index')}  "
                   f"app {header.get('app_version')}  CSP {header.get('csp_version')}")

    out.append("lines: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: str(kv[0]))))
    if first is not None and last is not None:
        out.append(f"session time: {st(first['session_time_s'])} to {st(last['session_time_s'])}  "
                   f"(sim time span {last['sim_time_s'] - first['sim_time_s']:.1f}s)")
        moved = last["replay_frame"] != first["replay_frame"]
        out.append(f"replay frame: {first['replay_frame']} to {last['replay_frame']}  "
                   f"replay time {first['replay_time_s']:.1f}s to {last['replay_time_s']:.1f}s  "
                   f"-> {'counts up live' if moved else 'DID NOT MOVE (A12)'}")

    if len(sample_times) > 1:
        span = sample_times[-1] - sample_times[0]
        rate = (len(sample_times) - 1) / span if span > 0 else 0.0
        gaps = [(b - a, a) for a, b in zip(sample_times, sample_times[1:]) if b - a > GAP_WARN_S]
        out.append(f"samples: {len(sample_times)} at {rate:.1f}/s, cars per sample "
                   f"{min(cars_per_sample)} to {max(cars_per_sample)}, gaps over {GAP_WARN_S:.0f}s: {len(gaps)}")
        for gap, at in gaps[:10]:
            out.append(f"  gap {gap:.1f}s at sim time {at:.1f}s")

    if events:
        out.append("events: " + ", ".join(f"{k} {v}" for k, v in sorted(events.items())))
    for e in notable:
        idx = e.get("car_index")
        who = f" car {idx} ({drivers.get(idx, '?')})" if idx is not None else ""
        out.append(f"  {st(e['session_time_s']):>10} {e['event']}{who}")

    out.append(f"contacts: {len(contacts)}")
    for c in contacts:
        idx = c["car_index"]
        out.append(f"  {st(c['session_time_s']):>10} lap {c.get('lap_count')} car {idx} ({drivers.get(idx, '?')}) "
                   f"hit {other_car(c['collided_with'])} depth {c.get('collision_depth', 0):.3f} "
                   f"speed {c.get('speed_kmh', 0):.0f} km/h remote {c.get('is_remote')}")

    for e in errors:
        problems.append(f"error line at {st(e['session_time_s'])} for {e.get('of_type')}: {e.get('message')}")
    return out, problems


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    path = Path(argv[1])
    if not path.is_file():
        print(f"not a file: {path}", file=sys.stderr)
        return 2
    out, problems = summarise(path)
    print("\n".join(out))
    for p in problems:
        print(f"PROBLEM: {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
