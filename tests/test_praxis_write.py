"""praxis writes: only the lines a command names change; the result parses or nothing is written."""
from __future__ import annotations
import re
import sys
from io import StringIO
from pathlib import Path
import pytest
from praxis import cli
from praxis.parse import parse_roadmap
from tests.praxis_helpers import ROADMAP, make_repo

ENTRY_RE = r"- L3 \[\d{4}-\d{2}-\d{2} [A-Z][a-z]{2} \d{2}:\d{2}:\d{2}( [0-9a-f]{8})?\] "


def _read(tmp_path: Path) -> str:
    with open(tmp_path / "ROADMAP.org", encoding="utf-8", newline="") as f:
        return f.read()


def _write(tmp_path: Path, text: str) -> None:
    with open(tmp_path / "ROADMAP.org", "w", encoding="utf-8", newline="") as f:
        f.write(text)


# ---- voce 3: stamp --entry ----

def test_stamp_entry(tmp_path: Path, capsys, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["stamp", "--entry"]) == 0
    assert re.fullmatch(r"L3 \[\d{4}-\d{2}-\d{2} [A-Z][a-z]{2} \d{2}:\d{2}:\d{2}( [0-9a-f]{8})?\]",
                        capsys.readouterr().out.strip())


# ---- voce 10: append ----

def test_append_only_adds_one_line(tmp_path: Path, capsys, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    before = _read(tmp_path)
    assert cli.main(["append", "Decisione: x."]) == 0
    after = _read(tmp_path)
    assert after.startswith(before) and re.fullmatch(ENTRY_RE + r"Decisione: x\.\n", after[len(before):])
    assert "- L3 [" in capsys.readouterr().out


def test_append_after_continuation_without_final_newline(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    text = ROADMAP.rstrip("\n") + "\n  continuation of L2"
    _write(tmp_path, text)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["append", "x"]) == 0
    after = _read(tmp_path)
    assert after.startswith(text + "\n") and re.fullmatch(ENTRY_RE + "x\n", after[len(text) + 1:])
    assert parse_roadmap(after).ledger[-2].text.endswith("continuation of L2")


def test_append_keeps_crlf(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    text = ROADMAP.replace("\n", "\r\n")
    _write(tmp_path, text)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["append", "x"]) == 0
    after = _read(tmp_path)
    assert after.startswith(text) and after.endswith("x\r\n") and "\n" not in after[len(text):].replace("\r\n", "")


def test_append_before_trailing_comment_and_blank_lines(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    text = ROADMAP + "\n# a comment\n"
    _write(tmp_path, text)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["append", "x"]) == 0
    after = _read(tmp_path)
    assert after.endswith("x\n\n# a comment\n") and after.startswith(ROADMAP)


def test_append_from_stdin_joins_lines(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "stdin", StringIO("a\nb\n"))
    assert cli.main(["append"]) == 0
    assert parse_roadmap(_read(tmp_path)).ledger[-1].text == "a b"


@pytest.mark.parametrize("text", ["", "   ", "L9 [2026-01-01] y"])
def test_append_refusals_leave_file(tmp_path: Path, capsys, monkeypatch, text):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    before = _read(tmp_path)
    assert cli.main(["append", text]) == 2
    assert _read(tmp_path) == before and capsys.readouterr().err


# ---- the write core ----

def test_apply_refuses_changed_file(tmp_path: Path):
    from praxis.write import WriteError, apply
    make_repo(tmp_path)
    p = tmp_path / "ROADMAP.org"
    original = _read(tmp_path)
    _write(tmp_path, original + "- L3 [2026-09-05 Fri] someone else\n")
    with pytest.raises(WriteError):
        apply(p, original, lambda lines: lines + ["- L4 [2026-09-05 Fri] mine\n"])
    assert _read(tmp_path).endswith("someone else\n")


def test_apply_refuses_unparsable_result(tmp_path: Path):
    from praxis.write import WriteError, apply
    make_repo(tmp_path)
    p = tmp_path / "ROADMAP.org"
    original = _read(tmp_path)
    with pytest.raises(WriteError):
        apply(p, original, lambda lines: lines + ["- L2 [2026-09-05 Fri] duplicate id\n"])
    assert _read(tmp_path) == original


def test_apply_keeps_file_mode(tmp_path: Path):
    from praxis.write import apply
    make_repo(tmp_path)
    p = tmp_path / "ROADMAP.org"
    p.chmod(0o640)
    apply(p, _read(tmp_path), lambda lines: lines + ["- L3 [2026-09-05 Fri] x\n"])
    assert p.stat().st_mode & 0o777 == 0o640


# ---- voce 11: set ----

def _diff_lines(a: str, b: str) -> list[tuple[str, str]]:
    import difflib
    return [(l[0], l[1:]) for l in difflib.ndiff(a.splitlines(), b.splitlines()) if l[:1] in "+-"]


def test_set_state_only_changes_heading(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    before = _read(tmp_path)
    assert cli.main(["set", "a3", "STRT"]) == 0
    assert _diff_lines(before, _read(tmp_path)) == [("-", " ** TODO a3 parity gate"), ("+", " ** STRT a3 parity gate")]


def test_set_done_with_evidence_done_and_entry_share_one_stamp(tmp_path: Path, monkeypatch):
    from praxis.render import format_stamp
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["set", "a5", "DONE", "--evidence", "traces/x.log", "--done",
                     "--entry", "a5 gate result: passed. ok. Choices not asked for: none."]) == 0
    rm = parse_roadmap(_read(tmp_path))
    a5 = rm.action("a5")
    assert a5.state == "DONE" and a5.evidence == "traces/x.log"
    assert rm.ledger[-1].id == "L3" and rm.ledger[-1].text.startswith("a5 gate result: passed.")
    assert format_stamp(a5.done) == format_stamp(rm.ledger[-1].stamp)


def test_set_inserts_fields_in_order_in_last_block(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    _write(tmp_path, ROADMAP.replace("- check :: false\n\n* Ledger", "- check :: false\n\n\n* Ledger"))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["set", "a7", "DONE", "--evidence", "e", "--done"]) == 0
    text = _read(tmp_path)
    block = text[text.index("** DONE a7"):text.index("* Ledger")]
    lines = block.split("\n")
    assert lines[0] == "** DONE a7 release per README"
    assert lines[1] == "- source :: README release procedure"
    assert lines[2] == "- evidence :: e"
    assert lines[3] == "- check :: false"
    assert lines[4].startswith("- done :: [")
    assert lines[5:] == ["", "", ""]


def test_set_replaces_evidence_and_keeps_done_on_revert(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["set", "a1", "STRT", "--evidence", "branch x.y.z; tag vx.y.z"]) == 0
    a1 = parse_roadmap(_read(tmp_path)).action("a1")
    assert a1.state == "STRT" and a1.evidence == "branch x.y.z; tag vx.y.z" and a1.done is not None


def test_set_unknown_action(tmp_path: Path, capsys, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    before = _read(tmp_path)
    assert cli.main(["set", "a99", "DONE"]) == 2
    assert _read(tmp_path) == before and "a99" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        cli.main(["set", "a3", "FINISHED"])


def test_set_reports_violations_without_blocking(tmp_path: Path, capsys, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["set", "a6", "DONE"]) == 0    # SIGNAL with no check: written, then reported
    out = capsys.readouterr().out
    assert "violation: a6: done_without_passing_check" in out and "violation: a6: done_without_stamp" in out


# ---- X-B1: link ----

def test_link_appends_to_met_by(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    before = _read(tmp_path)
    assert cli.main(["link", "a3", "C1"]) == 0
    assert _diff_lines(before, _read(tmp_path)) == [("-", " - C1 :: tag vx.y.z on main. Met by: a1 a7"),
                                                     ("+", " - C1 :: tag vx.y.z on main. Met by: a1 a7 a3")]


def test_link_adds_met_by_when_absent(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["link", "a5", "C3"]) == 0
    assert parse_roadmap(_read(tmp_path)).clauses[2].met_by == ["a5"]
    assert "- C3 :: date format option settled with the reviewer Met by: a5\n" in _read(tmp_path)


def test_link_on_multiline_clause(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    _write(tmp_path, ROADMAP.replace("- C2 :: speed vs previous measured in traces/. Met by: a4",
                                     "- C2 :: speed vs previous\n  measured in traces/. Met by: a4"))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["link", "a5", "C2"]) == 0
    text = _read(tmp_path)
    assert "  measured in traces/. Met by: a4 a5\n" in text and parse_roadmap(text).clauses[1].met_by == ["a4", "a5"]


def test_link_already_linked_and_unknown(tmp_path: Path, capsys, monkeypatch):
    make_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    before = _read(tmp_path)
    assert cli.main(["link", "a1", "C1"]) == 0
    assert "already" in capsys.readouterr().out and _read(tmp_path) == before
    assert cli.main(["link", "a99", "C1"]) == 2
    assert cli.main(["link", "a1", "C9"]) == 2
    assert _read(tmp_path) == before


# ---- final review I1: continuation lines as the parser reads them (any space or tab) ----

def test_append_after_tab_continuation(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    _write(tmp_path, ROADMAP.rstrip("\n") + "\n\tcontinued with a tab\n")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["append", "x"]) == 0
    rm = parse_roadmap(_read(tmp_path))
    assert rm.ledger[-2].text.endswith("continued with a tab") and rm.ledger[-1].text == "x"


def test_link_on_wrapped_met_by_list(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    _write(tmp_path, ROADMAP.replace("- C1 :: tag vx.y.z on main. Met by: a1 a7", "- C1 :: tag vx.y.z on main. Met by: a1\n  a7"))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["link", "a3", "C1"]) == 0
    assert parse_roadmap(_read(tmp_path)).clauses[0].met_by == ["a1", "a7", "a3"]


def test_set_evidence_replaces_tab_continuation(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    _write(tmp_path, ROADMAP.replace("- evidence :: staged diff", "- evidence :: staged diff\n\tsecond line of evidence"))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["set", "a2", "STRT", "--evidence", "new ev"]) == 0
    assert parse_roadmap(_read(tmp_path)).action("a2").evidence == "new ev"


def test_set_inserts_after_tab_continued_source(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    text = ROADMAP.replace("- source :: README release procedure\n- check :: false",
                           "- source :: README release procedure\n\tand the checklist\n- check :: false")
    _write(tmp_path, text)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["set", "a7", "TODO", "--evidence", "ev"]) == 0
    a7 = parse_roadmap(_read(tmp_path)).action("a7")
    assert a7.source == "README release procedure and the checklist" and a7.evidence == "ev"


def test_apply_refuses_a_result_that_changes_more_than_asked(tmp_path: Path):
    from praxis.write import WriteError, apply
    make_repo(tmp_path)
    original = _read(tmp_path)
    p = tmp_path / "ROADMAP.org"
    with pytest.raises(WriteError):   # the edit also renames a1: the expected delta is one ledger entry only
        apply(p, original, lambda lines: [l.replace("cut x.y.z", "cut X") for l in lines] + ["- L3 [2026-09-05 Fri] x\n"],
              expect=lambda old, new: new.actions == old.actions and len(new.ledger) == len(old.ledger) + 1)
    assert _read(tmp_path) == original


def test_set_and_link_keep_crlf(tmp_path: Path, monkeypatch):
    make_repo(tmp_path)
    _write(tmp_path, ROADMAP.replace("\n", "\r\n"))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["set", "a5", "DONE", "--evidence", "e", "--done", "--entry", "y"]) == 0
    assert cli.main(["link", "a3", "C1"]) == 0
    text = _read(tmp_path)
    assert "\n" not in text.replace("\r\n", "")
    assert parse_roadmap(text).clauses[0].met_by == ["a1", "a7", "a3"]
