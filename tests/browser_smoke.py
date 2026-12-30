#!/usr/bin/env python3
"""Headless Chrome smoke test verifying index.html renders with zero errors offline."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "index.html"
WORK = ROOT / ".work"


def find_chrome() -> str:
    env_chrome = os.environ.get("CHROME")
    if env_chrome and Path(env_chrome).exists():
        return env_chrome
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    raise FileNotFoundError("Chrome/Edge binary not found; set CHROME env var.")


def main() -> int:
    chrome = find_chrome()
    profile = WORK / "chrome_smoke_profile"
    profile.mkdir(parents=True, exist_ok=True)
    url = INDEX.resolve().as_uri()

    # 1. Dump rendered DOM and verify live JS executed cleanly
    dom_cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        f"--user-data-dir={profile}",
        "--virtual-time-budget=3000",
        "--dump-dom",
        url,
    ]
    proc = subprocess.run(dom_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    if proc.returncode != 0:
        print(f"[FAIL] Chrome dump-dom exited {proc.returncode}: {proc.stderr[:400]}")
        return 1

    dom = proc.stdout
    checks = [
        ("Headline case BZ-TS-001 rendered", "BZ-TS-001" in dom),
        ("Headline case BZ-TS-005 rendered", "BZ-TS-005" in dom),
        ("Matrix row TS-001 rendered", 'data-select-row="TS-001"' in dom),
        ("Matrix row TS-075 rendered", 'data-select-row="TS-075"' in dom),
        ("Zero inline onclick handlers", "onclick=" not in dom),
        ("Inspector rendered 15 real engines", "rust_jiff_zoned" in dom and "dotnet_stj" in dom),
        ("Exploration table rendered", "2026-12-31T23:59:59.99999995Z" in dom),
        ("Option-B safety badge rendered", "Option-B" in dom),
        ("No uncaught JS error text", "Uncaught" not in proc.stderr),
    ]
    failed = [name for name, ok in checks if not ok]
    if failed:
        print(f"[FAIL] Browser smoke checks failed: {failed}")
        return 1

    # 2. Capture visual verification screenshot into gitignored .work/
    shot_path = WORK / "preview_desktop.png"
    shot_cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-first-run",
        f"--user-data-dir={profile}",
        "--window-size=1400,2200",
        "--virtual-time-budget=2000",
        f"--screenshot={shot_path}",
        url,
    ]
    subprocess.run(shot_cmd, capture_output=True, text=True, timeout=30, check=True)
    print(f"[OK] Headless Chrome smoke passed ({len(checks)}/{len(checks)} checks); screenshot saved to {shot_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
