# agent-skill-secret-fixtures

A portable agent skill for resolving GitHub secret-scanning alerts caused
by fake credential fixtures in tests — plus the two stdlib-only scripts it
runs on. It works in Claude Code, Codex, and Gemini CLI as a skill, and in
ChatGPT or Gemini chat as a pasted playbook.

Test suites need realistic-looking credentials to prove a detector works,
and hosting secret scanners cannot tell a fixture from a leaked key. This
skill keeps the exact same runtime values in tests while removing every
literal secret-shaped string from the repo, so the alerts stop and the
tests keep passing.

## Install

```bash
git clone https://github.com/Gamttae/agent-skill-secret-fixtures.git
```

Then copy the directory into your agent's skills folder (same `SKILL.md`
format works in all of them):

| Tool | Skills folder |
| --- | --- |
| Claude Code | `~/.claude/skills/secret-fixtures` |
| Codex | `~/.codex/skills/secret-fixtures` |
| Gemini CLI | `~/.gemini/skills/secret-fixtures` |
| ChatGPT / Gemini chat | paste `SKILL.md` into a Custom GPT's or Gem's instructions, or attach it and say "follow this skill" |

Or copy the directory into any skills folder your Claude setup reads.
`SKILL.md` at the repo root is the skill; `scripts/` holds its tools.

## Use the scripts directly

No Claude needed — the scripts are plain Python 3.9+, zero dependencies.

```bash
# 1. Scan: prints file:line:type only, never the values
python scripts/scan_secrets.py .
python scripts/scan_secrets.py --format json .

# 2. Fix: split literals into runtime concatenations
python scripts/fix_fixtures.py tests/test_detectors.py tests/test_cli.py

# 3. Verify
python scripts/scan_secrets.py tests/   # expect: clean
python -m pytest                         # expect: all tests pass
```

Exit codes: `0` clean / done, `2` findings or changes needed, `1` usage
error.

## What it fixes

Literal secret-shaped strings in test fixtures: Google API keys,
OpenAI/Anthropic keys, GitHub tokens, AWS keys, Slack tokens/webhooks,
Stripe keys, and PEM private-key headers. Each literal becomes a
three-part concatenation (`"aaa" + "bbb" + "ccc"`), so the runtime value
is identical but no single literal matches a secret pattern anymore.

## What it does not do

- **Real credentials.** If a flagged value is, or might be, real: rotate
  or revoke it first. Splitting a real key into chunks hides it from
  scanners without making it safe — it is still in git history.
- **Leaks in real code.** A secret in application code or a `.env` file
  is a leak, not a fixture: rotate it.
- **Printing secrets.** Reports carry file, line, and type only. Values
  are never printed, in any output mode.

## Dismissing the alert

Removing the literal does not auto-close the alert. After the fix is
pushed, dismiss it on the alert page with reason **Used in tests**:

> Invented test fixture, not a live credential. Fixtures are now
> assembled at runtime so the literal no longer appears in the repo.

No rotation is needed for an invented fixture.

## Origin

Built from a real alert: `llm-log-scrub` was flagged for a Google API
key shape in `tests/test_detectors.py`. The value was an invented
fixture. The fix split 16 literals across 3 test files; the suite (133
tests) still passed, the scanner reported clean, and the alert was
dismissed as "Used in tests".

## Development

Tests need pytest (`pip install pytest`); `python -m unittest` finds
0 tests because the suite is plain test functions, not unittest.TestCase classes.

```bash
python -m pytest          # 18 tests
```

## License

MIT
