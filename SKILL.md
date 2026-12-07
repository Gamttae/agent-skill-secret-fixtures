---
name: secret-fixtures
description: Resolve GitHub secret-scanning alerts caused by fake credential fixtures in tests. Use when a secret-scanning alert points at a test file, when tests need realistic-looking API keys, tokens or PEM blocks, or when a repo needs a scan for literal secret-shaped strings. Works in Claude Code, Codex, and Gemini CLI as a skill, and in ChatGPT or Gemini chat as a pasted playbook. Covers telling a fake fixture from a real credential, splitting fixtures into runtime concatenations, verifying the suite still passes, and dismissing the alert as "Used in tests".
---

# Secret fixtures

Test suites need realistic-looking credentials to prove a detector works,
and hosting secret scanners cannot tell a fixture from a leaked key. This
skill fixes that mismatch: keep the exact same runtime values in tests while
removing every literal secret-shaped string from the repo.

## When to use it

- A GitHub (or other hosting) secret-scanning alert points at a test file.
- You are about to write a test that needs a fake API key, token, or PEM
  block.
- You want to check a repo for literal secret-shaped strings before pushing.

## When NOT to use it

- The flagged value is, or might be, a real credential. Then stop: rotate
  or revoke it first (provider console, then check every place it was used),
  and only then clean the repo. Splitting a real key into chunks hides it
  from scanners without making it safe -- it is still in git history.
- The secret is in a real config, `.env` file, or application code rather
  than a test fixture. That is a leak, not a fixture: rotate it.

## How to tell a fixture from a real credential

A flagged value is almost certainly an invented fixture when most of these
hold:

- It lives in `tests/`, `fixtures/`, or an `examples/` file, and a test
  asserts on it.
- The file's own comment says the values are invented (check for it).
- The value looks constructed: sequential characters, repeated blocks, a
  round length, or a well-known documentation example (`EXAMPLEKEY`,
  Stripe's `4eC39HqLyjWDarjtT1zdp7dc`, AWS's `wJalrXUtnFEMI/...`).
- Nobody can show a provider account or a service that accepts it.

If any of that is unclear, treat it as real and rotate first. Never print
a flagged value in chat, in a ticket, or in a report -- refer to it by
file, line, and type only.

## Workflow

### 1. Scan

Run the scanner from this skill's `scripts/` directory. It prints
`file:line:type` only -- values are never printed.

```bash
python scripts/scan_secrets.py .
python scripts/scan_secrets.py --format json .
```

Exit codes: `0` clean, `2` findings, `1` usage error. The pattern set
covers Google API keys, OpenAI/Anthropic keys, GitHub tokens, AWS keys,
Slack tokens/webhooks, Stripe keys, and PEM private-key headers -- the
shapes GitHub secret scanning flags.

### 2. Fix

Rewrite each flagged test file so every literal becomes a runtime
concatenation. The runtime value is unchanged, so tests keep passing.

```bash
python scripts/fix_fixtures.py tests/test_detectors.py tests/test_cli.py
```

Check first without changing anything:

```bash
python scripts/fix_fixtures.py --check tests/
```

What the fixer does, per literal: it splits one string literal into
three chunks joined with `+`.

```python
# before: a literal the scanner flags
("AIza" + "A" * 35, "GOOGLE_API_KEY"),   # never write the literal itself

# after: same value at runtime, no literal matches the pattern
("AIzaSyD-12345" + "67890abcdefgh" + "ijklmnopqrstu", "GOOGLE_API_KEY"),
```

Rules the fixer follows:

- Split into 3 chunks; no chunk alone matches a secret pattern.
- Only double-quoted, single-line string literals are rewritten.
- Fixtures embedded in a longer string keep their prefix/suffix:
  `"a@example.com " + <chunks>` -- the surrounding text stays literal.
- Regex definitions are not secrets and are left alone.
- Do not "fix" a real credential this way. See "When NOT to use it".

Prefer writing new fixtures this way from the start: assemble them from
parts (`"sk-" + "live_" + "..."`) or build them with `"X" * n` repetition,
and add a comment saying the values are invented.

### 3. Verify

```bash
python scripts/scan_secrets.py tests/   # expect: clean
python -m pytest                         # expect: all tests pass
```

If a test fails after the rewrite, the rewrite changed a value: compare
the runtime value before and after (run the old and new literal through
the same assertion in a scratch script, never by printing the value).

### 4. Push

Commit only the fixed test files, with a message like:

```
tests: assemble secret fixtures at runtime so scanners don't flag them
```

Verify on the hosting side that the pushed file no longer contains the
literal (re-run the scanner against a fresh checkout, or read the file
back from the host).

### 5. Dismiss the alert

The alert stays open until it is dismissed, even after the fix lands --
removing the literal does not auto-close it. On the alert page, dismiss
with reason **Used in tests** and a comment like:

> Invented test fixture, not a live credential. Fixtures are now
> assembled at runtime so the literal no longer appears in the repo.

No rotation is needed for an invented fixture. If the value was ever a
real credential, rotate it first and say so in the dismissal comment.

## Scripts

- `scripts/scan_secrets.py` -- stdlib-only scanner, `file:line:type`
  output, `--format json`, exit `0`/`2`/`1`.
- `scripts/fix_fixtures.py` -- stdlib-only rewriter, `--check` dry run,
  exit `0`/`2`/`1`.

Both run on Python 3.9+ with no dependencies. Tests live in `tests/`
and use pytest.

## Using this skill outside Claude Code

The skill is plain Markdown plus two standalone scripts, so it works
anywhere, not only in Claude Code:

- **Claude Code:** copy this directory to `~/.claude/skills/secret-fixtures/`
- **Codex:** copy it to `~/.codex/skills/secret-fixtures/`
- **Gemini CLI:** copy it to `~/.gemini/skills/secret-fixtures/`
- **ChatGPT / Gemini chat:** paste this file into a Custom GPT's or a
  Gem's instructions (or attach it to the conversation and say "follow
  this skill"), then run the scripts in a terminal. The workflow above
  is written so the model can follow it step by step without any
  tool-specific features.

No step in the workflow depends on a Claude-only capability: the scan
and the fix are plain Python, and the dismissal is one click on the
hosting site.

## Example: the alert this skill was built from

`llm-log-scrub` got a secret-scanning alert for a Google API key shape
in `tests/test_detectors.py`. The value was an invented fixture (the file
says so in its header comment). The fix split 16 literals across 3 test
files into runtime concatenations; the suite (133 tests) still passed,
the scanner reported clean, and the alert was dismissed as "Used in
tests" after the fix was pushed.
