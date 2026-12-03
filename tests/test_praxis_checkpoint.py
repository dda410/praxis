from __future__ import annotations
from praxis.checkpoint import build_checkpoint, checkpoint_view
from praxis.model import CheckResult
from praxis.parse import parse_roadmap
from praxis.render import to_dict
from tests.praxis_helpers import ROADMAP

LEDGER = """\
- L3 [2026-10-02 Thu 10:00 0a1b2c3d] Signer decided a3 is stepwise: parse; configure; overlay.
- L4 [2026-10-02 Thu 10:05 0a1b2c3d] a3 started: fit. Stepwise: parse; configure; overlay. Prior: x. Regulates against: y. Tacit: none.
- L5 [2026-10-02 Thu 10:30 0a1b2c3d] Recontact: head moved; a3 unchanged.
- L6 [2026-10-02 Thu 11:00 0a1b2c3d] Signer's decision: C1 reworded. Supersedes the entry of 2026-09-03 on C1 (L1).
- L7 [2026-10-02 Thu 11:10 0a1b2c3d] A rule for the whole delivery: never push.
"""


def _doc():
    rm = parse_roadmap(ROADMAP + LEDGER)
    results = {a.id: CheckResult("passed", 0) for a in rm.actions}
    return to_dict(rm, results, {a.id: [] for a in rm.actions}, "x.y.z")


def test_blocks_in_file_order_clauses_then_actions_then_unmentioned():
    ids = [b.id for b in build_checkpoint(_doc())]
    assert ids[:3] == ["C1", "C2", "C3"] and ids[3:10] == ["a1", "a2", "a3", "a4", "a5", "a6", "a7"]
    assert ids[-1] == "unmentioned"


def test_a3_block_latest_first_signer_before_machine_with_markers():
    b = next(b for b in build_checkpoint(_doc()) if b.id == "a3")
    assert [e["id"] for e in b.entries] == ["L4", "L3", "L5"]
    assert "stepwise" in b.entries[0]["markers"] and "stepwise" in b.entries[1]["markers"]
    assert b.entries[2]["markers"] == []


def test_c1_block_has_supersedes_marker():
    b = next(b for b in build_checkpoint(_doc()) if b.id == "C1")
    assert [e["id"] for e in b.entries] == ["L6"]   # L1 cites only commits, so it names no clause
    assert "supersedes" in b.entries[0]["markers"]


def test_unmentioned_block_holds_entries_naming_nothing_latest_first():
    b = build_checkpoint(_doc())[-1]
    assert [e["id"] for e in b.entries] == ["L7", "L1"]


def test_head_shows_state_and_result():
    blocks = build_checkpoint(_doc())
    assert next(b.head for b in blocks if b.id == "a1").startswith("a1 DONE ✅")
    assert next(b.head for b in blocks if b.id == "C1").startswith("C1 ")


def test_view_prints_markers_and_folds_entries():
    out = checkpoint_view(build_checkpoint(_doc()))
    assert "⟂ supersedes" in out and "⟂ stepwise" in out and "L7" in out
    assert "\n  " not in out.split("L7")[1].split("\n")[0]   # one line per entry


# --- the block of the questions (docs/praxis-spec.md, section 3, checkpoint) ---

from datetime import date

ASKS = """\
- L3 [2026-09-04 Thu] a1 gate result: passed. Tag cut. Against the prior: a rebase was needed. Asked: verdict; read. Choices not asked for: none.
- L4 [2026-09-04 Thu] a1 prior resolved: refuted. Read: the summary. I expected no rebase.
- L5 [2026-09-05 Fri] C1 now says x. Decision prior: fewer reverts by the end of the month. Evidence: L1.
- L6 [2026-09-06 Sat] A rule for commits. Decision prior: not given, asked once. Evidence: tacit.
- L7 [2026-09-07 Sun] C1 says y; supersedes the entry of 2026-09-05 (L5), which stood 2 days. Evidence: L5.
"""


def _asks_doc(ledger: str = ASKS):
    rm = parse_roadmap(ROADMAP + ledger)
    results = {a.id: CheckResult("passed", 0) for a in rm.actions}
    return to_dict(rm, results, {a.id: [] for a in rm.actions}, "x.y.z")


def test_asks_block_absent_without_the_new_phrases():
    assert [b.id for b in build_checkpoint(_doc())][-1] == "unmentioned"
    assert "asks" not in checkpoint_view(build_checkpoint(_doc()))


def test_asks_block_lines():
    block = build_checkpoint(_asks_doc(), today=date(2026, 9, 17))[-1]
    assert block.id == "asks" and block.head == "asks" and block.entries == []
    assert block.lines == [
        "verdict         asked 1  answered 1  bare 0",
        "read            asked 1  answered 1  bare 0  the work 0  the summary 1  nothing 0",
        "decision prior  asked 2  answered 1  bare 0  open 1  confirmed 0  refuted 0  not readable 0  superseded 1",
        "  L5  open  12 days  superseded by L7",
    ]


def test_asks_block_lists_only_open_decision_priors_oldest_first():
    ledger = ASKS + ("- L8 [2026-09-08 Mon] C2 says z. Decision prior: one more signal closed. Evidence: L1.\n"
                     "- L9 [2026-09-09 Tue] L5 prior resolved: confirmed. Fewer reverts indeed.\n")
    lines = build_checkpoint(_asks_doc(ledger), today=date(2026, 9, 10))[-1].lines
    assert lines[3:] == ["  L8  open  2 days"]


def test_asks_block_is_printed_as_it_is_and_has_no_empty_marker():
    out = checkpoint_view(build_checkpoint(_asks_doc(), today=date(2026, 9, 17)))
    tail = out.splitlines()[-5:]
    assert tail == ["asks",
                    "verdict         asked 1  answered 1  bare 0",
                    "read            asked 1  answered 1  bare 0  the work 0  the summary 1  nothing 0",
                    "decision prior  asked 2  answered 1  bare 0  open 1  confirmed 0  refuted 0  not readable 0  superseded 1",
                    "  L5  open  12 days  superseded by L7"]


# --- a61: the block of the rules ---

def test_rules_block_absent_without_rules():
    assert "rules" not in [b.id for b in build_checkpoint(_doc())]


def test_rules_block_before_asks_with_what_amended_each():
    ledger = ASKS + ("- L8 [2026-09-08 Mon] Rule: every commit names its action. Evidence: tacit.\n"
                     "- L9 [2026-09-09 Tue] A detail; supersedes the entry of 2026-09-08 (L8) for merges. Evidence: L8.\n")
    blocks = build_checkpoint(_asks_doc(ledger), today=date(2026, 9, 17))
    assert [b.id for b in blocks][-2:] == ["rules", "asks"]
    rules_block = blocks[-2]
    assert [e["id"] for e in rules_block.entries] == ["L8"]
    assert "amended by L9" in rules_block.entries[0]["markers"]
    out = checkpoint_view(blocks)
    assert out.index("\nrules\n") < out.index("\nasks\n") and "⟂ amended by L9" in out
