"""Scan a directory for literal secret-shaped strings.

Reports file:line:type only -- secret values are never printed, so the
report itself is safe to paste into a ticket or a chat.

Exit codes: 0 = clean, 2 = at least one literal found, 1 = usage error.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

# Same pattern set GitHub secret scanning uses for the common provider
# tokens. These are shapes, not secrets: a regex can never be a credential.
PATTERNS = {
    "google_api_key": r"AIza[0-9A-Za-z_\-]{35}",
    "openai_key": r"sk-[A-Za-z0-9]{20,}",
    "anthropic_key": r"sk-ant-[A-Za-z0-9\-]{10,}",
    "github_token": r"(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}",
    "aws_access_key": r"(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}",
    "aws_secret": r"aws_secret_access_key\s*=\s*[A-Za-z0-9/+=]{40}",
    "slack_token": r"xox[baprs]-[A-Za-z0-9\-]{10,}",
    "slack_webhook": r"https://hooks\.slack\.com/services/T[0-9A-Z]+/B[0-9A-Z]+/[A-Za-z0-9]+",
    "stripe_key": r"(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}",
    "private_key": r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----",
}

COMBINED = re.compile("|".join(f"(?P<{name}>{pat})" for name, pat in PATTERNS.items()))

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache"}
SKIP_SUFFIXES = {".pyc", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2"}


def scan_file(path: pathlib.Path) -> list[dict]:
    """Return findings for one file. Values are never included."""
    try:
        text = path.read_text(errors="ignore")
    except OSError:
        return []
    findings = []
    for match in COMBINED.finditer(text):
        line = text[: match.start()].count("\n") + 1
        findings.append(
            {
                "source": str(path),
                "line": line,
                "type": match.lastgroup or "unknown",
                "length": len(match.group(0)),
            }
        )
    return findings


def scan_tree(root: pathlib.Path) -> list[dict]:
    findings = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix in SKIP_SUFFIXES:
            continue
        findings.extend(scan_file(path))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="scan-secrets",
        description="Report literal secret-shaped strings (file:line:type only).",
    )
    parser.add_argument("path", nargs="?", default=".", help="file or directory to scan")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args(argv)

    target = pathlib.Path(args.path)
    if not target.exists():
        print(f"scan-secrets: no such file or directory: {args.path}", file=sys.stderr)
        return 1
    findings = scan_file(target) if target.is_file() else scan_tree(target)

    if args.format == "json":
        print(json.dumps({"clean": not findings, "total": len(findings), "findings": findings}, indent=2))
    else:
        for item in findings:
            print(f"{item['source']}:{item['line']} {item['type']}")
        print(f"{len(findings)} finding(s)" if findings else "clean")
    return 2 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
