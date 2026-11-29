"""praxis capture: run a command, keep its output in traces/ with the `# captured` line."""
from __future__ import annotations
import re
from pathlib import Path
from praxis import cli
from tests.praxis_helpers import make_repo


def test_capture_writes_header_output_exit(tmp_path: Path, capsys, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    rc = cli.main(["capture", "a5", "--slug", "t", "--", "echo hi | tr a-z A-Z; exit 3"])
    assert rc == 3
    p = next((tmp_path / "traces").glob("a5-t-*.log"))
    lines = p.read_text().splitlines()
    assert re.fullmatch(r"# captured \d{4}-\d{2}-\d{2} for a5: echo hi \| tr a-z A-Z; exit 3", lines[0])
    assert "HI" in lines and lines[-1] == "# exit 3"
    assert str(p.relative_to(tmp_path)) in capsys.readouterr().out


def test_capture_never_overwrites(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["capture", "a5", "--slug", "t", "--", "echo one"]) == 0
    assert cli.main(["capture", "a5", "--slug", "t", "--", "echo two"]) == 0
    paths = list((tmp_path / "traces").glob("a5-t-*"))
    second = next(p for p in paths if p.name.endswith("-2.log"))
    first = next(p for p in paths if not p.name.endswith("-2.log"))
    assert len(paths) == 2 and "two" in second.read_text() and "one" in first.read_text()


def test_capture_joins_argv_and_creates_traces(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    (tmp_path / "traces").rmdir()
    monkeypatch.chdir(tmp_path)
    assert cli.main(["capture", "a5", "--slug", "t", "--", "echo", "a", "b"]) == 0
    text = next((tmp_path / "traces").glob("a5-t-*.log")).read_text()
    assert "for a5: echo a b\n" in text and "\na b\n" in text


def test_capture_refusals(tmp_path: Path, capsys, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["capture", "a99", "--slug", "t", "--", "true"]) == 2
    assert cli.main(["capture", "a5", "--slug", "a b", "--", "true"]) == 2
    assert cli.main(["capture", "a5", "--slug", "t"]) == 2
    assert list((tmp_path / "traces").iterdir()) == []


def test_capture_form_works_on_older_argparse(tmp_path: Path):
    """The documented form, `capture a5 --slug t -- cmd`, under an older Python's argparse (3.11's
    leaves a `*` positional empty when an option sits between the id and `--`)."""
    import shutil
    import subprocess
    import pytest
    py = shutil.which("python3.11")
    if py is None:
        pytest.skip("no python3.11 on PATH")
    make_repo(tmp_path)
    src = Path(__file__).resolve().parent.parent / "src"
    proc = subprocess.run([py, "-c", "import sys; from praxis import cli; sys.exit(cli.main(sys.argv[1:]))",
                           "capture", "a5", "--slug", "t", "--", "echo", "a", "b"],
                          cwd=tmp_path, env={"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "\na b\n" in next((tmp_path / "traces").glob("a5-t-*.log")).read_text()
