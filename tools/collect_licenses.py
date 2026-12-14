#!/usr/bin/env python3
"""Write THIRD_PARTY_LICENSES.txt for CrashReport.exe (D32): CrashReport's own license, then the license of
everything PyInstaller bundles into the exe, read from the installed packages. BSD and MIT require these
notices in binary distributions. Run before `pyinstaller crashreport.spec`:
    python tools/collect_licenses.py
"""
import sys
from importlib import metadata
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "THIRD_PARTY_LICENSES.txt"
# Bundled in the exe: pywebview and what it needs on Windows, and PyInstaller's bootloader and runtime hooks.
BUNDLED = ["pywebview", "pythonnet", "clr_loader", "cffi", "pycparser", "proxy_tools", "bottle",
           "typing_extensions", "pyinstaller", "pyinstaller-hooks-contrib"]


def license_texts(dist: metadata.Distribution) -> list[str]:
    texts = []
    for f in dist.files or []:
        name = f.name.upper()
        if name.startswith(("LICENSE", "LICENCE", "COPYING")) and "dist-info" in str(f.parent).lower():
            texts.append(Path(f.locate()).read_text(encoding="utf-8", errors="replace").strip())
    return texts


def main() -> int:
    parts = ["CrashReport.exe contains CrashReport (MIT license, below), Python and the packages listed after it, "
             "each under its own license.",
             "=" * 78, f"CrashReport\n\n{(REPO / 'LICENSE').read_text(encoding='utf-8').strip()}"]
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if not python_license.is_file():
        print(f"missing: {python_license}", file=sys.stderr)
        return 1
    parts += ["=" * 78, f"Python {sys.version.split()[0]}\n\n{python_license.read_text(encoding='utf-8').strip()}"]
    missing = []
    for name in BUNDLED:
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            missing.append(name)
            continue
        texts = license_texts(dist)
        declared = dist.metadata.get("License-Expression") or dist.metadata.get("License") or ""
        if not texts:
            if not declared:
                missing.append(name)
                continue
            texts = [f"License: {declared} (no license file in the package)"]
        parts += ["=" * 78, f"{dist.metadata['Name']} {dist.version}" + (f" ({declared.splitlines()[0]})" if declared else "")
                  + "\n\n" + "\n\n".join(texts)]
    if missing:
        print("no license found for: " + ", ".join(missing), file=sys.stderr)
        return 1
    OUT.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
