#!/usr/bin/env python3
"""Validate a CrashReport incident package against the LFM rules in docs/LFM_RULES.md.

Usage: python3 tools/validate_package.py <package_dir> [--blue-flag]

A package folder holds one video, report.md and report.json.
Exit code 0 = valid, 1 = problems found, 2 = bad usage.
"""
import json
import struct
import subprocess
import sys
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mkv", ".mov"}
MAX_SECONDS = 180.0


def mp4_duration(path: Path) -> float:
    """Duration from the MP4/MOV header (moov/mvhd), so no ffprobe is needed for OBS's mp4 files."""
    with path.open("rb") as f:
        end = path.stat().st_size
        pos = 0
        while pos + 8 <= end:  # top-level boxes: find moov
            f.seek(pos)
            size, kind = struct.unpack(">I4s", f.read(8))
            header = 8
            if size == 1:
                size, header = struct.unpack(">Q", f.read(8))[0], 16
            elif size == 0:
                size = end - pos
            if size < header:
                break
            if kind == b"moov":
                moov = f.read(size - header)
                i = 0
                while i + 8 <= len(moov):
                    bsize, bkind = struct.unpack(">I4s", moov[i:i + 8])
                    if bkind == b"mvhd":
                        body = moov[i + 8:i + bsize]
                        if body[0] == 1:
                            timescale, duration = struct.unpack(">IQ", body[20:32])
                        else:
                            timescale, duration = struct.unpack(">II", body[12:20])
                        return duration / timescale
                    if bsize < 8:
                        break
                    i += bsize
                break
            pos += size
    raise ValueError("no moov/mvhd box: not a finished MP4 (was the recording stopped?)")


def video_duration(path: Path) -> float:
    if path.suffix.lower() in (".mp4", ".mov"):
        return mp4_duration(path)
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return float(out)


def validate(package: Path, blue_flag: bool = False) -> list[str]:
    problems: list[str] = []

    videos = [p for p in package.iterdir() if p.suffix.lower() in VIDEO_EXTS]
    if len(videos) != 1:
        problems.append(f"R2: expected exactly 1 video, found {len(videos)}")

    report_md = package / "report.md"
    if not report_md.is_file() or not report_md.read_text(encoding="utf-8").strip():
        problems.append("R16: report.md missing or empty")

    report_json = package / "report.json"
    data = None
    if not report_json.is_file():
        problems.append("report.json missing")
    else:
        try:
            data = json.loads(report_json.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"report.json is not valid JSON: {exc}")

    if len(videos) == 1 and not blue_flag:
        try:
            seconds = video_duration(videos[0])
            if seconds > MAX_SECONDS:
                problems.append(f"R13: video is {seconds:.1f}s, max is {MAX_SECONDS:.0f}s")
        except (subprocess.CalledProcessError, FileNotFoundError, ValueError) as exc:
            problems.append(f"R13: could not read video duration ({exc})")

    if data is not None:
        if not str(data.get("comment_draft", "")).strip():
            problems.append("R16: comment_draft is empty")
        if not data.get("report_deadline_iso"):
            problems.append("R17: report_deadline_iso missing")

        persp = data.get("video", {}).get("perspectives", [])
        if not persp:
            problems.append("R5: no perspectives listed")
        else:
            # R5: the standings app is on screen from the start (whole video, D18) or shown first.
            if not any(p.get("type") == "standings" and p.get("start_s", -1) == 0 for p in persp):
                problems.append("R5: standings must be shown from the start of the video")
            drivers = data.get("incident", {}).get("drivers", [])
            # The reporter picks who to report (D21), so the package names the reporter and the others involved.
            if not any(d.get("role") == "reporter" for d in drivers) or len(drivers) < 2:
                problems.append("R8: need the reporter and at least one other driver")
            for d in drivers:
                idx = d.get("car_index")
                for kind, rule in (("chase_far", "R8"), ("cockpit", "R9")):
                    if not any(p.get("type") == kind and p.get("car_index") == idx for p in persp):
                        problems.append(f"{rule}: no {kind} perspective for {d.get('name')} (car {idx})")
    return problems


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    if len(args) != 1 or not Path(args[0]).is_dir():
        print(__doc__)
        return 2
    problems = validate(Path(args[0]), blue_flag="--blue-flag" in argv)
    if problems:
        print("INVALID")
        for p in problems:
            print(" -", p)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
