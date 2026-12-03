"""a61: several roadmaps in one project. A new roadmap lives in roadmaps/<slug>/ROADMAP.org with its
traces beside it; one in the project root keeps working as before. docs/praxis-spec.md, sections 1 and 3."""
from __future__ import annotations
import json
import subprocess
from pathlib import Path
import pytest
from praxis import cli
from tests.praxis_helpers import ROADMAP

CLOSED = ROADMAP.replace("#+OPENED: 2026-09-03\n", "#+OPENED: 2026-09-03\n#+CLOSED: 2026-10-01\n")


def make_project(tmp_path: Path, root: str | None = None, folders: dict[str, str] | None = None) -> Path:
    """A git project with a roadmap in its root (`open`, `closed` or None) and one per slug in
    roadmaps/<slug>/, each titled after where it lives so that a test can tell which was read."""
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)

    def write(home: Path, state: str, title: str) -> None:
        home.mkdir(parents=True, exist_ok=True)
        (home / "traces").mkdir(exist_ok=True)
        text = (CLOSED if state == "closed" else ROADMAP).replace("#+TITLE: orrery x.y.z — roadmap", f"#+TITLE: {title}")
        (home / "ROADMAP.org").write_text(text, encoding="utf-8")

    if root:
        write(tmp_path, root, "in the root")
    for slug, state in (folders or {}).items():
        write(tmp_path / "roadmaps" / slug, state, f"in {slug}")
    return tmp_path


def _status(capsys, *extra: str) -> tuple[int, dict | None, str]:
    rc = cli.main(["status", "--json", "--no-checks", "--no-ledger", *extra])
    out, err = capsys.readouterr()
    return rc, (json.loads(out) if rc in (0, 1) else None), err


def test_root_roadmap_reads_exactly_as_before(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, root="open"))
    rc, d, _ = _status(capsys)
    assert rc == 0 and d["path"] == "ROADMAP.org" and d["title"] == "in the root"


def test_open_root_wins_over_open_folders(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, root="open", folders={"a": "open", "b": "open"}))
    rc, d, _ = _status(capsys)
    assert rc == 0 and d["title"] == "in the root"


def test_the_only_open_folder_is_chosen(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, folders={"a": "closed", "b": "open"}))
    rc, d, _ = _status(capsys)
    assert rc == 0 and d["title"] == "in b" and d["path"] == "roadmaps/b/ROADMAP.org"


def test_closed_root_gives_way_to_an_open_folder(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, root="closed", folders={"a": "open"}))
    rc, d, _ = _status(capsys)
    assert rc == 0 and d["title"] == "in a"


def test_a_closed_root_alone_is_still_read(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, root="closed", folders={"a": "closed"}))
    rc, d, _ = _status(capsys)
    assert rc == 0 and d["title"] == "in the root" and d["closed"] == "2026-10-01"


def test_several_open_folders_exit_2_and_name_the_slugs_in_order(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, folders={"zeta": "open", "alpha": "open", "old": "closed"}))
    rc, d, err = _status(capsys)
    assert rc == 2 and d is None
    assert err.strip() == "error: several roadmaps open: alpha zeta; name one with --roadmap"


def test_nothing_open_and_no_root_says_no_roadmap_here(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, folders={"old": "closed"}))
    rc, _, err = _status(capsys)
    assert rc == 2 and err.strip() == "error: no ROADMAP.org here"


def test_a_folder_without_a_roadmap_is_ignored(tmp_path: Path, capsys, monkeypatch):
    make_project(tmp_path, folders={"a": "open"})
    (tmp_path / "roadmaps" / "empty").mkdir()
    (tmp_path / "roadmaps" / "notes.txt").write_text("x")
    monkeypatch.chdir(tmp_path)
    rc, d, _ = _status(capsys)
    assert rc == 0 and d["title"] == "in a"


def test_roadmap_option_names_one_and_reaches_a_closed_one(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, root="open", folders={"a": "open", "old": "closed"}))
    rc, d, _ = _status(capsys, "--roadmap", "a")
    assert rc == 0 and d["title"] == "in a"
    rc, d, _ = _status(capsys, "--roadmap", "old")
    assert rc == 0 and d["title"] == "in old" and d["closed"] == "2026-10-01"


def test_roadmap_option_with_an_unknown_slug(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, folders={"a": "open"}))
    rc, _, err = _status(capsys, "--roadmap", "nope")
    assert rc == 2 and "no ROADMAP.org at" in err and "roadmaps/nope/ROADMAP.org" in err


def test_path_and_roadmap_exclude_each_other(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, root="open", folders={"a": "open"}))
    rc, _, err = _status(capsys, "--roadmap", "a", "--path", "ROADMAP.org")
    assert rc == 2 and err.strip() == "error: --path and --roadmap exclude each other"


@pytest.mark.parametrize("slug", ["../x", "a b", "a/b", ""])
def test_bad_slug_is_refused(tmp_path: Path, capsys, monkeypatch, slug):
    monkeypatch.chdir(make_project(tmp_path, folders={"a": "open"}))
    rc, _, err = _status(capsys, "--roadmap", slug)
    assert rc == 2 and "--roadmap must be made of letters, digits" in err


def test_path_to_any_other_place_keeps_its_own_folder_as_root(tmp_path: Path, capsys, monkeypatch):
    make_project(tmp_path)
    home = tmp_path / "praxis" / "1.3.0"
    home.mkdir(parents=True)
    (home / "ROADMAP.org").write_text(ROADMAP, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    rc, d, _ = _status(capsys, "--path", "praxis/1.3.0/ROADMAP.org")
    assert rc == 0 and d["path"] == "ROADMAP.org"


def test_project_root_of_a_folder_roadmap_and_of_any_other(tmp_path: Path):
    assert cli.project_root(tmp_path / "roadmaps" / "a" / "ROADMAP.org") == tmp_path
    assert cli.project_root(tmp_path / "ROADMAP.org") == tmp_path
    assert cli.project_root(tmp_path / "praxis" / "1.3.0" / "ROADMAP.org") == tmp_path / "praxis" / "1.3.0"
    assert cli.project_root(tmp_path / "roadmaps" / "a" / "other.org") == tmp_path / "roadmaps" / "a"


def test_every_command_takes_the_roadmap_option(tmp_path: Path, capsys, monkeypatch):
    monkeypatch.chdir(make_project(tmp_path, root="open", folders={"a": "open"}))
    assert cli.main(["append", "--roadmap", "a", "A decision."]) == 0
    capsys.readouterr()
    assert "A decision." in (tmp_path / "roadmaps" / "a" / "ROADMAP.org").read_text(encoding="utf-8")
    assert "A decision." not in (tmp_path / "ROADMAP.org").read_text(encoding="utf-8")
    assert cli.main(["ledger", "--roadmap", "a", "--last", "1"]) == 0
    assert "A decision." in capsys.readouterr().out
    assert cli.main(["set", "a3", "STRT", "--roadmap", "a"]) == 0
    assert cli.main(["context", "a3", "--roadmap", "a", "--no-checks"]) == 0
    assert cli.main(["checkpoint", "--roadmap", "a", "--no-checks"]) == 0
    assert cli.main(["stamp", "--entry", "--roadmap", "a"]) == 0
    assert capsys.readouterr().out.strip().splitlines()[-1].startswith("L4 [")


# ---- checks, traces and captures of a roadmap in a folder: everything runs from the project root ----

def _folder_project(tmp_path: Path, edit=lambda t: t) -> Path:
    """A project whose only roadmap is roadmaps/a/ROADMAP.org, its text passed through `edit`."""
    make_project(tmp_path, folders={"a": "open"})
    f = tmp_path / "roadmaps" / "a" / "ROADMAP.org"
    f.write_text(edit(f.read_text(encoding="utf-8")), encoding="utf-8")
    return tmp_path


def _action(d: dict, aid: str) -> dict:
    return next(a for a in d["actions"] if a["id"] == aid)


def _full_status(capsys) -> dict:
    cli.main(["status", "--json", "--no-ledger"])
    return json.loads(capsys.readouterr().out)


def test_check_runs_from_the_project_root(tmp_path: Path, capsys, monkeypatch):
    _folder_project(tmp_path, lambda t: t.replace("- check :: test -f traces/timing.log", "- check :: test -f marker.txt"))
    (tmp_path / "marker.txt").write_text("x")
    monkeypatch.chdir(tmp_path)
    assert _action(_full_status(capsys), "a4")["result"] == "passed"


def test_full_trace_path_in_a_check_closes_and_the_short_form_is_unclosable(tmp_path: Path, capsys, monkeypatch):
    _folder_project(tmp_path, lambda t: t.replace("- check :: test -f traces/timing.log", "- check :: test -f roadmaps/a/traces/timing.log"))
    (tmp_path / "roadmaps" / "a" / "traces" / "timing.log").write_text("x")
    (tmp_path / "roadmaps" / "a" / "traces" / "parity.log").write_text("PASS\n")
    monkeypatch.chdir(tmp_path)
    d = _full_status(capsys)
    assert _action(d, "a4")["result"] == "passed"          # the full path, from the project root
    assert _action(d, "a3")["result"] == "unclosable"      # `traces/parity.log`: the short form finds nothing here


def test_full_path_not_yet_there_is_unclosable_not_failed(tmp_path: Path, capsys, monkeypatch):
    _folder_project(tmp_path, lambda t: t.replace("- check :: test -f traces/timing.log", "- check :: test -f roadmaps/a/traces/timing.log"))
    monkeypatch.chdir(tmp_path)
    assert _action(_full_status(capsys), "a4")["result"] == "unclosable"


def test_full_trace_path_resolves_and_short_form_dangles(tmp_path: Path, capsys, monkeypatch):
    _folder_project(tmp_path, lambda t: t.replace("- source :: parser branch ab12cd3", "- source :: roadmaps/a/traces/ok.log")
                                         .replace("- source :: setpoint C2", "- source :: traces/ok.log"))
    (tmp_path / "roadmaps" / "a" / "traces" / "ok.log").write_text("x")
    monkeypatch.chdir(tmp_path)
    d = _full_status(capsys)
    assert _action(d, "a2")["links"] == [{"kind": "trace", "ref": "roadmaps/a/traces/ok.log", "field": "source", "resolved": True}]
    assert _action(d, "a2")["violations"] == []
    assert _action(d, "a4")["links"] == [{"kind": "trace", "ref": "traces/ok.log", "field": "source", "resolved": False}]
    assert "dangling_link" in _action(d, "a4")["violations"]


def test_short_form_still_works_for_a_root_roadmap_and_another_roadmaps_trace_resolves(tmp_path: Path, capsys, monkeypatch):
    make_project(tmp_path, root="open", folders={"a": "open"})
    f = tmp_path / "ROADMAP.org"
    f.write_text(f.read_text(encoding="utf-8").replace("- source :: parser branch ab12cd3", "- source :: traces/ok.log; roadmaps/a/traces/theirs.log"), encoding="utf-8")
    (tmp_path / "traces" / "ok.log").write_text("x")
    (tmp_path / "roadmaps" / "a" / "traces" / "theirs.log").write_text("x")
    monkeypatch.chdir(tmp_path)
    d = _full_status(capsys)
    assert [(l["ref"], l["resolved"]) for l in _action(d, "a2")["links"]] == [("traces/ok.log", True), ("roadmaps/a/traces/theirs.log", True)]
    assert _action(d, "a2")["violations"] == []


def test_capture_writes_in_the_roadmap_home_and_runs_from_the_root(tmp_path: Path, capsys, monkeypatch):
    _folder_project(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["capture", "a1", "--roadmap", "a", "--slug", "where", "--", "pwd"]) == 0
    printed = capsys.readouterr().out.strip()
    assert printed.startswith("roadmaps/a/traces/a1-where-") and printed.endswith(".log")
    body = (tmp_path / printed).read_text(encoding="utf-8").splitlines()
    assert Path(body[1]).resolve() == tmp_path.resolve()
    assert not (tmp_path / "traces").exists()


def test_recontact_runs_from_the_project_root(tmp_path: Path, capsys, monkeypatch):
    _folder_project(tmp_path, lambda t: t.replace("#+PRAXIS: 2", "#+PRAXIS: 3").replace("#+TODO:", "#+RECONTACT: test -f marker.txt\n#+TODO:"))
    (tmp_path / "marker.txt").write_text("x")
    monkeypatch.chdir(tmp_path)
    assert _full_status(capsys)["recontact"]["exit"] == 0


def test_check_at_runs_from_the_worktree_root_with_the_roadmaps_traces(tmp_path: Path, capsys, monkeypatch):
    _folder_project(tmp_path, lambda t: t.replace("- check :: test -f traces/timing.log", "- check :: test -f marker.txt && test -f roadmaps/a/traces/timing.log"))
    (tmp_path / "marker.txt").write_text("x")
    (tmp_path / "roadmaps" / "a" / "traces" / "timing.log").write_text("x")
    git = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
    subprocess.run(git + ["add", "marker.txt"], cwd=tmp_path, check=True)
    subprocess.run(git + ["commit", "-q", "-m", "marker"], cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["check", "a4", "--at", "HEAD"]) == 0   # marker.txt from the commit, the trace linked in from the roadmap's home
    assert "passed" in capsys.readouterr().out


def test_mentions_ignore_ids_inside_a_full_trace_path():
    from praxis.links import mentions
    assert mentions("see roadmaps/a12/traces/a13-x-L4.log and a2") == ["a2"]


# ---- found by the final review ----

def test_an_empty_closed_line_leaves_the_root_roadmap_open(tmp_path: Path, capsys, monkeypatch):
    make_project(tmp_path, root="open", folders={"a": "open"})
    f = tmp_path / "ROADMAP.org"
    f.write_text(f.read_text(encoding="utf-8").replace("#+OPENED: 2026-09-03\n", "#+OPENED: 2026-09-03\n#+CLOSED:\n"), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    rc, d, _ = _status(capsys)
    assert rc == 0 and d["title"] == "in the root" and d["closed"] is None


def test_a_repository_that_lives_in_a_folder_named_roadmaps_keeps_itself_as_root(tmp_path: Path, capsys, monkeypatch):
    repo = tmp_path / "roadmaps" / "mine"
    repo.mkdir(parents=True)
    make_project(repo, root="open")
    f = repo / "ROADMAP.org"
    f.write_text(f.read_text(encoding="utf-8").replace("- check :: test -f traces/timing.log", "- check :: test -f marker.txt"), encoding="utf-8")
    (repo / "marker.txt").write_text("x")
    monkeypatch.chdir(repo)
    cli.main(["status", "--json", "--no-ledger"])
    d = json.loads(capsys.readouterr().out)
    assert d["path"] == "ROADMAP.org" and _action(d, "a4")["result"] == "passed"
    assert cli.main(["capture", "a1", "--slug", "where", "--", "pwd"]) == 0
    assert capsys.readouterr().out.strip().startswith("traces/a1-where-")


def test_a_folder_whose_name_is_no_slug_is_not_a_roadmap(tmp_path: Path, capsys, monkeypatch):
    make_project(tmp_path, folders={"a": "open", "my slug": "open"})
    monkeypatch.chdir(tmp_path)
    rc, d, _ = _status(capsys)
    assert rc == 0 and d["title"] == "in a"


@pytest.mark.parametrize("slug", [".", ".."])
def test_dot_and_dot_dot_are_no_slugs(tmp_path: Path, capsys, monkeypatch, slug):
    monkeypatch.chdir(make_project(tmp_path, root="open", folders={"a": "open"}))
    rc, _, err = _status(capsys, "--roadmap", slug)
    assert rc == 2 and "--roadmap must be made of letters, digits" in err
