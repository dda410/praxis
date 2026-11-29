from __future__ import annotations
from pathlib import Path
from praxis.checks import run_all, run_check, unclosable_paths
from praxis.parse import parse_roadmap
from tests.praxis_helpers import ROADMAP, make_repo


def test_passed_and_failed(tmp_path: Path):
    assert run_check("true", tmp_path, 5).result == "passed"
    r = run_check("false", tmp_path, 5)
    assert r.result == "failed" and r.returncode == 1


def test_absent_when_empty(tmp_path: Path):
    assert run_check("", tmp_path, 5).result == "absent"
    assert run_check("   ", tmp_path, 5).result == "absent"


def test_output_is_captured_not_printed(tmp_path: Path, capfd):
    r = run_check("echo hello; echo err 1>&2", tmp_path, 5)
    assert r.stdout.strip() == "hello" and r.stderr.strip() == "err"
    out, err = capfd.readouterr()
    assert out == "" and err == ""


def test_runs_from_repo_root(tmp_path: Path):
    (tmp_path / "marker").write_text("x")
    assert run_check("test -f marker", tmp_path, 5).result == "passed"


def test_pipe_works(tmp_path: Path):
    assert run_check("echo a | grep -q a", tmp_path, 5).result == "passed"


def test_timeout(tmp_path: Path):
    assert run_check("sleep 3", tmp_path, 1).result == "timeout"


def test_unclosable_paths_detects_missing_traces(tmp_path: Path):
    (tmp_path / "traces").mkdir()
    (tmp_path / "traces" / "have.log").write_text("PASS")
    cmd = "grep -q PASS traces/have.log && test -f traces/missing.log"
    assert unclosable_paths(cmd, tmp_path) == ["traces/missing.log"]


def test_unclosable_result_without_running(tmp_path: Path):
    (tmp_path / "traces").mkdir()
    r = run_check("grep -q PASS traces/none.log", tmp_path, 5)
    assert r.result == "unclosable" and r.returncode is None


def test_unclosable_glob_with_no_matching_file(tmp_path: Path):
    (tmp_path / "traces").mkdir()
    cmd = "ls traces/a6-reply-*.eml 2>/dev/null | grep -q ."
    assert unclosable_paths(cmd, tmp_path) == ["traces/a6-reply-*.eml"]
    assert run_check(cmd, tmp_path, 5).result == "unclosable"


def test_glob_check_passes_once_a_matching_file_exists(tmp_path: Path):
    (tmp_path / "traces").mkdir()
    (tmp_path / "traces" / "a6-reply-x.eml").write_text("x")
    cmd = "ls traces/a6-reply-*.eml 2>/dev/null | grep -q ."
    assert unclosable_paths(cmd, tmp_path) == []
    assert run_check(cmd, tmp_path, 5).result == "passed"


def test_run_all_keys_by_action_id(tmp_path: Path):
    root = make_repo(tmp_path)
    results = run_all(parse_roadmap(ROADMAP), root, 5)
    assert set(results) == {f"a{i}" for i in range(1, 8)}
    assert results["a1"].result == "passed"
    assert results["a2"].result == "absent"
    assert results["a3"].result == "unclosable"
    assert results["a5"].result == "passed"
    assert results["a7"].result == "failed"


def test_run_all_only_runs_the_named_actions(tmp_path):
    from praxis.checks import run_all
    from praxis.parse import parse_roadmap
    from tests.praxis_helpers import ROADMAP, make_repo
    make_repo(tmp_path)
    rm = parse_roadmap(ROADMAP, path="ROADMAP.org")
    results = run_all(rm, tmp_path, 5, only={"a1", "a7"})
    assert set(results) == {"a1", "a7"}
    assert results["a1"].result == "passed" and results["a7"].result == "failed"


def test_exit_3_is_pending_even_with_no_output(tmp_path: Path):
    from praxis.checks import run_check
    r = run_check("exit 3", tmp_path, 5)
    assert r.result == "pending" and r.returncode == 3 and r.stdout == ""


def test_exit_4_is_still_failed(tmp_path: Path):
    from praxis.checks import run_check
    assert run_check("exit 4", tmp_path, 5).result == "failed"


# ---- a48 voce 5: check --at <commit> ----

def _two_commits(tmp_path):
    import subprocess
    def git(*a):
        return subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q")
    git("config", "user.email", "t@t"); git("config", "user.name", "t")
    (tmp_path / "f").write_text("old\n"); git("add", "f"); git("commit", "-qm", "c1")
    c1 = git("rev-parse", "HEAD")
    (tmp_path / "f").write_text("new\n"); git("commit", "-qam", "c2")
    return c1, git("rev-parse", "HEAD")


def test_check_at_reads_old_commit(tmp_path):
    from praxis.checks import run_check_at
    c1, c2 = _two_commits(tmp_path)
    assert run_check_at("git show HEAD:f | grep -q old", tmp_path, c1, 30).result == "passed"
    assert run_check_at("git show HEAD:f | grep -q old", tmp_path, c2, 30).result == "failed"


def test_check_at_links_untracked_traces(tmp_path):
    from praxis.checks import run_check_at
    c1, _ = _two_commits(tmp_path)
    (tmp_path / "traces").mkdir(); (tmp_path / "traces" / "x.log").write_text("ok")
    assert run_check_at("test -f traces/x.log", tmp_path, c1, 30).result == "passed"


def test_check_at_bad_commit_and_no_leftover_worktree(tmp_path):
    import subprocess
    import pytest
    from praxis.checks import run_check_at
    c1, _ = _two_commits(tmp_path)
    with pytest.raises(ValueError):
        run_check_at("true", tmp_path, "nonexistent", 30)
    run_check_at("false", tmp_path, c1, 30)
    lines = subprocess.run(["git", "worktree", "list"], cwd=tmp_path, capture_output=True, text=True).stdout.splitlines()
    assert len(lines) == 1


def test_check_at_outside_git(tmp_path):
    import pytest
    from praxis.checks import run_check_at
    with pytest.raises(ValueError):
        run_check_at("true", tmp_path, "HEAD", 30)


def test_check_at_with_roadmap_in_a_subdirectory(tmp_path):
    """The check runs in the roadmap's directory inside the worktree, as a plain check does."""
    import subprocess
    from praxis.checks import run_check, run_check_at
    def git(*a):
        return subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q"); git("config", "user.email", "t@t"); git("config", "user.name", "t")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "data.txt").write_text("x\n")
    git("add", "sub/data.txt"); git("commit", "-qm", "c1")
    (tmp_path / "sub" / "traces").mkdir(); (tmp_path / "sub" / "traces" / "t.log").write_text("ok")
    root = tmp_path / "sub"
    assert run_check("test -f data.txt && test -f traces/t.log", root, 30).result == "passed"
    assert run_check_at("test -f data.txt && test -f traces/t.log", root, "HEAD", 30).result == "passed"
