"""Snapshot a finished run so later runs cannot overwrite it.

Usage:
    python archive.py <tag> <time_limit_seconds> [logfile ...]

Copies results/<tag>_* and the named log files into
results/runs/<tag>_<limit>s_<HHMM>/.
"""
import shutil
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent


def archive(tag, limit, logs=()):
    stamp = time.strftime("%H%M")
    dest = BASE / "results" / "runs" / f"{tag}_{limit}s_{stamp}"
    dest.mkdir(parents=True, exist_ok=True)
    copied = []
    for f in sorted((BASE / "results").glob(f"{tag}_*")):
        if f.is_file():
            shutil.copy2(f, dest / f.name)
            copied.append(f.name)
    for log in logs:
        p = Path(log)
        if not p.is_absolute():
            p = BASE / p
        if p.is_file():
            shutil.copy2(p, dest / p.name)
            copied.append(p.name)
    print(f"archived {len(copied)} file(s) -> results/runs/{dest.name}/")
    for c in copied:
        print(f"    {c}")
    return dest


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: python archive.py <tag> <time_limit> [logfile ...]")
    archive(sys.argv[1], sys.argv[2], sys.argv[3:])
