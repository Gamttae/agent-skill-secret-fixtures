"""Tests for the fixture fixer: same runtime value, no literal left."""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from fix_fixtures import fix_file, fix_line, split_secret  # noqa: E402
from scan_secrets import scan_file  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def test_split_chunks_are_too_short_to_match():
    for secret in ["AIza" + "A" * 35, "sk-" + "b" * 28, "ghp_" + "C" * 36]:
        chunks = split_secret(secret)
        assert "".join(chunks) == secret
        assert len(chunks) == 3
        assert all(len(c) < 20 for c in chunks)


def test_fix_line_keeps_runtime_value():
    # Build the real literal line instead of hardcoding a secret shape.
    secret = "AIza" + "D" * 35
    line = f'        ("{secret}", "GOOGLE_API_KEY"),'
    new, count = fix_line(line)
    assert count == 1
    assert secret not in new
    namespace: dict = {}
    exec("result = (" + new.strip().rstrip(",") + ")", namespace)
    assert namespace["result"][0] == secret


def test_fix_line_with_prefix_and_suffix():
    secret = "sk-" + "e" * 28
    line = f'    text = "a@example.com {secret}\\n"'
    new, count = fix_line(line)
    assert count == 1
    assert secret not in new
    namespace: dict = {}
    exec(new.strip(), namespace)
    assert namespace["text"] == f"a@example.com {secret}\n"


def test_fix_line_leaves_clean_lines_alone():
    line = '    x = "hello world"\n'
    new, count = fix_line(line)
    assert (new, count) == (line, 0)


def test_fix_file_removes_all_literals(tmp_path):
    google = "AIza" + "F" * 35
    openai = "sk-" + "g" * 28
    path = tmp_path / "test_x.py"
    path.write_text(
        f'GOOGLE = "{google}"\nOPENAI = "{openai}"\nCLEAN = "ok"\n'
    )
    assert fix_file(path) == 2
    assert scan_file(path) == []
    namespace: dict = {}
    exec(path.read_text(), namespace)
    assert namespace["GOOGLE"] == google
    assert namespace["OPENAI"] == openai


def test_check_mode_changes_nothing(tmp_path):
    secret = "AIza" + "H" * 35
    path = tmp_path / "test_x.py"
    path.write_text(f'GOOGLE = "{secret}"\n')
    assert fix_file(path, check=True) == 1
    assert secret in path.read_text()
    assert scan_file(path) != []


def test_cli_check_exit_codes(tmp_path):
    secret = "ghp_" + "I" * 36
    path = tmp_path / "test_x.py"
    path.write_text(f'TOKEN = "{secret}"\n')
    check = subprocess.run(
        [sys.executable, str(SCRIPTS / "fix_fixtures.py"), "--check", str(path)],
        capture_output=True,
        text=True,
    )
    assert check.returncode == 2
    assert secret in path.read_text()
    run = subprocess.run(
        [sys.executable, str(SCRIPTS / "fix_fixtures.py"), str(path)],
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0
    assert scan_file(path) == []


def test_pem_header_is_split(tmp_path):
    path = tmp_path / "test_x.py"
    header = "-----BEGIN " + "RSA PRIVATE KEY-----"
    path.write_text('text = "before\\n' + header + '\\nMIIE\\n"\n')
    assert fix_file(path) == 1
    assert scan_file(path) == []
    namespace: dict = {}
    exec(path.read_text(), namespace)
    assert header in namespace["text"]


def test_missing_file_exits_one(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "fix_fixtures.py"), str(tmp_path / "nope.py")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
