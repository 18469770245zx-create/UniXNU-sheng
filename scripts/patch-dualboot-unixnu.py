#!/usr/bin/env python3
"""Patch ShengUfs RootLayout.h so XNU reads/writes the dual-boot 'unixnu' GPT partition
instead of HyperOS's 'userdata' partition."""
from pathlib import Path
import sys

TARGET = Path(__file__).resolve().parents[1] / "drivers" / "ShengUfs" / "RootLayout.h"
OLD = 'static const char wanted[] = "userdata";'
NEW = 'static const char wanted[] = "unixnu";'


def main() -> int:
    if not TARGET.is_file():
        print(f"ERROR: missing {TARGET}", file=sys.stderr)
        return 1
    text = TARGET.read_text(encoding="utf-8")
    if NEW in text and OLD not in text:
        print(f"OK: {TARGET} already targets 'unixnu'")
        return 0
    count = text.count(OLD)
    if count != 1:
        print(f"ERROR: expected 1 occurrence of {OLD!r} in {TARGET}, found {count}", file=sys.stderr)
        return 1
    TARGET.write_text(text.replace(OLD, NEW, 1), encoding="utf-8", newline="\n")
    verify = TARGET.read_text(encoding="utf-8")
    if NEW not in verify or OLD in verify:
        print("ERROR: verification failed after patch", file=sys.stderr)
        return 1
    print(f"PATCHED: {TARGET} -> targets 'unixnu' partition only (HyperOS userdata protected)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
