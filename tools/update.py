"""In-tool updates (D40): ask GitHub whether a newer CrashReport.exe is released, download it when the user says
so, and start it: the new exe installs itself over this one (install.install_self) and updates the in-game app.

Besides obs-websocket on localhost this is CrashReport's only network use (CLAUDE.md): one HTTPS request to
GitHub's API (at most once a day, or when the user presses Check now) and the download of the exe. It sends
nothing about the user: no settings, names or logs; the User-Agent is "CrashReport/<version>". Python's
standard library only (urllib, hashlib).
"""
import hashlib
import json
import re
import urllib.request
from pathlib import Path

import paths
from version import VERSION

REPO = "LaurensVR3/CrashReport"
LATEST_API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_PAGE = f"https://github.com/{REPO}/releases/latest"
ASSET = "CrashReport.exe"
DAY_S = 24 * 3600
DOWNLOAD_DIR = paths.LOCAL / "CrashReport" / "update"  # uninstall removes %LOCALAPPDATA%\CrashReport


def version_tuple(text: str) -> tuple[int, ...]:
    """'v0.0.4' -> (0, 0, 4)."""
    return tuple(int(n) for n in re.findall(r"\d+", text.split("-")[0])[:3])


def is_newer(version: str, current: str = VERSION) -> bool:
    return bool(version) and version_tuple(version) > version_tuple(current)


def release_info(data: dict) -> dict | None:
    """From GitHub's releases/latest answer: the version, the exe's download URL, its size and SHA-256 (GitHub's
    asset digest, when it gives one). None without a published CrashReport.exe."""
    if data.get("draft") or data.get("prerelease"):
        return None
    asset = next((a for a in data.get("assets", []) if a.get("name") == ASSET), None)
    if asset is None or not str(asset.get("browser_download_url", "")).startswith(f"https://github.com/{REPO}/"):
        return None
    digest = asset.get("digest") or ""
    return {"version": str(data.get("tag_name", "")).lstrip("v"), "url": asset["browser_download_url"],
            "size": int(asset.get("size") or 0), "sha256": digest[7:].lower() if digest.startswith("sha256:") else "",
            "page": data.get("html_url") or RELEASES_PAGE}


def _request(url: str, accept: str) -> urllib.request.Request:
    return urllib.request.Request(url, headers={"User-Agent": f"CrashReport/{VERSION}", "Accept": accept})


def fetch_latest(timeout_s: float = 8) -> dict | None:
    with urllib.request.urlopen(_request(LATEST_API, "application/vnd.github+json"), timeout=timeout_s) as answer:
        return release_info(json.load(answer))


def download(info: dict, on_progress=None, dest_dir: Path = DOWNLOAD_DIR) -> Path:
    """Download the release's exe into dest_dir and check its size and SHA-256. Returns the exe's path."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    part = dest_dir / (ASSET + ".part")
    sha, done = hashlib.sha256(), 0
    with urllib.request.urlopen(_request(info["url"], "application/octet-stream"), timeout=30) as answer, \
            part.open("wb") as f:
        while chunk := answer.read(1 << 20):
            f.write(chunk)
            sha.update(chunk)
            done += len(chunk)
            if on_progress:
                on_progress(done, info["size"])
    return verified(part, done, sha.hexdigest(), info)


def verified(part: Path, size: int, sha256: str, info: dict) -> Path:
    """The downloaded file becomes CrashReport.exe only if it is whole and the one GitHub published."""
    if info["size"] and size != info["size"] or info["sha256"] and sha256 != info["sha256"]:
        part.unlink(missing_ok=True)
        raise RuntimeError("The download was incomplete or damaged. Try again.")
    exe = part.with_name(ASSET)
    exe.unlink(missing_ok=True)
    part.rename(exe)
    return exe
