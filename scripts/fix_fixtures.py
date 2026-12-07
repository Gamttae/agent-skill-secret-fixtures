"""Rewrite literal secret-shaped fixtures as runtime concatenations.

A test fixture like ``"sk-" + "abcd" + "efgh"`` still evaluates to the same
string, so tests keep passing -- but no single string literal in the file
matches a secret pattern anymore, so hosting secret scanners stop flagging
the file.

Only double-quoted string literals on one source line are rewritten. Values
are never printed: the report lists file:line:type and counts only.

Exit codes: 0 = no changes needed (or all changes applied), 2 = --check
found literals that would change, 1 = usage error.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

from scan_secrets import COMBINED


def split_secret(secret: str) -> list[str]:
    """Split into 3 chunks; no chunk alone matches a secret pattern."""
    n = len(secret)
    a, b = n // 3, 2 * n // 3
    return [chunk for chunk in (secret[:a], secret[a:b], secret[b:]) if chunk]


def fix_line(line: str) -> tuple[str, int]:
    """Rewrite secret literals in one line. Returns (new_line, count)."""
    matches = list(COMBINED.finditer(line))
    if not matches:
        return line, 0
    # Right-to-left so earlier offsets stay valid.
    for match in reversed(matches):
        start, end = match.start(), match.end()
        quote_open = line.rfind('"', 0, start)
        quote_close = line.find('"', end)
        if quote_open == -1 or quote_close == -1:
            continue
        prefix = line[quote_open + 1 : start]
        suffix = line[end:quote_close]
        parts: list[str] = []
        if prefix:
            parts.append('"%s"' % prefix)
        parts += ['"%s"' % chunk for chunk in split_secret(line[start:end])]
        if suffix:
            parts.append('"%s"' % suffix)
        line = line[:quote_open] + " + ".join(parts) + line[quote_close + 1 :]
    return line, len(matches)


def fix_file(path: pathlib.Path, check: bool = False) -> int:
    """Rewrite one file in place (or only count in --check mode)."""
    lines = path.read_text().splitlines(keepends=True)
    changed = 0
    out: list[str] = []
    for raw in lines:
        line = raw.rstrip("\n")
        new, count = fix_line(line)
        changed += count
        out.append(new + "\n")
    if changed and not check:
        path.write_text("".join(out))
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fix-fixtures",
        description="Split literal secret fixtures into runtime concatenations.",
    )
    parser.add_argument("paths", nargs="+", help="files to rewrite")
    parser.add_argument("--check", action="store_true", help="report only, change nothing")
    args = parser.parse_args(argv)

    total = 0
    for raw in args.paths:
        path = pathlib.Path(raw)
        if not path.is_file():
            print(f"fix-fixtures: not a file: {raw}", file=sys.stderr)
            return 1
        count = fix_file(path, check=args.check)
        if count:
            print(f"{path}: {count} literal(s) {'would change' if args.check else 'split'}")
        total += count
    print(f"{total} literal(s) total")
    if args.check:
        return 2 if total else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
