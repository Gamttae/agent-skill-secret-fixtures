"""Tests for the secret scanner: shapes found, values never printed."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from scan_secrets import COMBINED, scan_file, scan_tree  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def write(tmp_path, name, content):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


def test_clean_file_has_no_findings(tmp_path):
    path = write(tmp_path, "a.py", 'x = "hello world"\n')
    assert scan_file(path) == []


def test_regex_definition_is_not_a_secret(tmp_path):
    # The pattern itself contains "AIza" but must not match.
    path = write(tmp_path, "a.py", 'PATTERN = r"\\bAIza[0-9A-Za-z_\\-]{35}\\b"\n')
    assert scan_file(path) == []


def test_each_provider_shape_is_found(tmp_path):
    cases = {
        "google_api_key": "AIza" + "A" * 35,
        "openai_key": "sk-" + "a" * 28,
        "anthropic_key": "sk-ant-api03-" + "a" * 20,
        "github_token": "ghp_" + "A" * 36,
        "aws_access_key": "AKIA" + "A" * 16,
        "slack_token": "xoxb-" + "a" * 12,
        "stripe_key": "sk_live_" + "a" * 24,
        "private_key": "-----BEGIN " + "RSA PRIVATE KEY-----",
    }
    for secret_type, value in cases.items():
        path = write(tmp_path, f"{secret_type}.txt", f"key = {value}\n")
        found = scan_file(path)
        assert len(found) == 1, (secret_type, found)
        assert found[0]["type"] == secret_type
        assert "value" not in found[0]


def test_report_never_contains_the_value(tmp_path):
    value = "AIza" + "B" * 35
    path = write(tmp_path, "a.py", f'token = "{value}"\n')
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "scan_secrets.py"), str(path)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert value not in result.stdout
    assert value not in result.stderr
    assert "google_api_key" in result.stdout


def test_json_report_has_no_value_field(tmp_path):
    value = "sk-" + "c" * 28
    path = write(tmp_path, "a.py", f'token = "{value}"\n')
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "scan_secrets.py"), "--format", "json", str(path)],
        capture_output=True,
        text=True,
    )
    report = json.loads(result.stdout)
    assert report["total"] == 1
    assert value not in result.stdout
    assert set(report["findings"][0]) == {"source", "line", "type", "length"}


def test_clean_tree_exits_zero(tmp_path):
    write(tmp_path, "a.py", 'x = 1\n')
    assert scan_tree(tmp_path) == []


def test_tree_skips_git_and_pycache(tmp_path):
    write(tmp_path, ".git/config", "AIza" + "D" * 35)
    write(tmp_path, "__pycache__/a.pyc", "AIza" + "D" * 35)
    write(tmp_path, "real.py", "AIza" + "D" * 35)
    found = scan_tree(tmp_path)
    assert [item["source"] for item in found] == [str(tmp_path / "real.py")]


def test_line_numbers_are_correct(tmp_path):
    path = write(tmp_path, "a.py", "a = 1\nb = 2\ntoken = \"" + "AIza" + "E" * 35 + "\"\n")
    found = scan_file(path)
    assert found[0]["line"] == 3


def test_missing_path_exits_one(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "scan_secrets.py"), str(tmp_path / "nope")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
