from __future__ import annotations
from praxis.invariants import asks, clause_met, decision_priors, flags, prior_states, read_states, summary, uplinks, violations
from praxis.model import CheckResult
from praxis.parse import parse_roadmap
from tests.praxis_helpers import ROADMAP


def _results(**kw: str) -> dict[str, CheckResult]:
    base = {f"a{i}": CheckResult("absent") for i in range(1, 8)}
    for k, v in kw.items():
        base[k] = CheckResult(v)
    return base


def test_clean_roadmap_has_no_violations():
    v = violations(parse_roadmap(ROADMAP), _results(a1="passed"))
    assert all(codes == [] for codes in v.values())
    assert set(v) == {f"a{i}" for i in range(1, 8)}


def test_done_with_failing_check():
    v = violations(parse_roadmap(ROADMAP), _results(a1="failed"))
    assert v["a1"] == ["done_without_passing_check"]


def test_done_with_absent_check_even_when_checks_skipped():
    text = ROADMAP.replace("** STRT a2 land the new parser", "** DONE a2 land the new parser")
    v = violations(parse_roadmap(text), None)
    assert "done_without_passing_check" in v["a2"]
    assert "done_without_passing_check" not in v["a1"]  # has a check; skipped -> not judged


def test_done_without_stamp():
    text = ROADMAP.replace("- done :: [2026-09-03 Wed 10:12 0a1b2c3d]\n", "")
    v = violations(parse_roadmap(text), _results(a1="passed"))
    assert v["a1"] == ["done_without_stamp"]


def test_done_stamp_without_session_is_a_flag_not_a_violation():
    text = ROADMAP.replace("[2026-09-03 Wed 10:12 0a1b2c3d]", "[2026-09-03 Wed 10:12]")
    rm = parse_roadmap(text)
    assert violations(rm, _results(a1="passed"))["a1"] == []
    assert "a1: done stamp has no session" in flags(rm)


def test_clause_without_met_by_is_a_flag():
    rm = parse_roadmap(ROADMAP)
    assert flags(rm)[0] == "C3: no Met by"


def test_no_source_on_strt_and_done():
    text = ROADMAP.replace("- source :: parser branch ab12cd3\n", "")
    v = violations(parse_roadmap(text), _results(a1="passed"))
    assert "no_source" in v["a2"] and "phantom" in v["a2"]


def test_phantom_on_todo_without_source_but_not_signal():
    text = ROADMAP.replace("- source :: ledger 2026-09-03\n", "").replace("- source :: verbal 2026-09-03\n", "")
    v = violations(parse_roadmap(text), _results(a1="passed"))
    assert v["a3"] == ["phantom"] and v["a6"] == []


def test_skip_requires_ledger_mention_whole_word():
    text = ROADMAP.replace("** TODO a4 speed vs previous", "** SKIP a4 speed vs previous")
    assert violations(parse_roadmap(text), _results(a1="passed"))["a4"] == ["skip_without_ledger"]
    text2 = text + "- L3 [2026-09-04] a40 struck for unrelated reasons.\n"
    assert violations(parse_roadmap(text2), _results(a1="passed"))["a4"] == ["skip_without_ledger"]
    text3 = text + "- L3 [2026-09-04] a4 struck: speed claimed from the previous release instead.\n"
    assert violations(parse_roadmap(text3), _results(a1="passed"))["a4"] == []


def test_clause_met_requires_all_named_actions_done():
    rm = parse_roadmap(ROADMAP)
    c1, c2, c3 = rm.clauses
    assert clause_met(rm, c1) is False  # a7 is TODO
    assert clause_met(rm, c3) is False  # no Met by
    done = parse_roadmap(ROADMAP.replace("** TODO a7 release per README", "** DONE a7 release per README"))
    assert clause_met(done, done.clauses[0]) is True


def test_summary_counts():
    rm = parse_roadmap(ROADMAP)
    s = summary(rm, violations(rm, _results(a1="failed")))
    assert s == {"done": 1, "open": 5, "signal": 1, "clauses": 3, "clauses_met": 0, "violations": 1, "phantoms": 0,
                 "priors": {"confirmed": 0, "refuted": 0, "not_readable": 0, "unresolved": 0},
                 "asks": ZERO_ASKS}


def test_dangling_link_only_from_ledger_and_trace_links():
    from praxis.links import Link
    rm = parse_roadmap(ROADMAP)
    links = {a.id: [] for a in rm.actions}
    links["a7"] = [Link("commit", "f00dfa1", "source", False), Link("trace", "traces/x", "source", None)]
    assert violations(rm, _results(a1="passed"), links)["a7"] == []
    links["a7"] = [Link("trace", "traces/x", "source", False)]
    assert violations(rm, _results(a1="passed"), links)["a7"] == ["dangling_link"]
    assert violations(rm, _results(a1="passed"))["a7"] == []   # no links given: not checked


def test_violations_skip_check_verdict_for_actions_without_a_result():
    from praxis.invariants import violations
    from praxis.model import CheckResult
    from praxis.parse import parse_roadmap
    from tests.praxis_helpers import ROADMAP
    rm = parse_roadmap(ROADMAP.replace("- check :: true", "- check :: false"), path="ROADMAP.org")
    # a1 is DONE with a check but no result was gathered: neither confirmed nor accused
    assert violations(rm, {"a7": CheckResult("failed")})["a1"] == []
    assert violations(rm, {"a1": CheckResult("failed")})["a1"] == ["done_without_passing_check"]


# ---- up-links: every action owes a path to a clause, through Met by or through the source of an
# action it fed (manifest lines 624-627); derived, reported as flags, SIGNAL and SKIP exempt.

def test_uplink_direct_through_met_by():
    up = uplinks(parse_roadmap(ROADMAP))
    assert up["a1"] == ["a1", "C1"] and up["a4"] == ["a4", "C2"]


def test_uplink_through_source_chain_with_range():
    text = ROADMAP.replace("- source :: setpoint C2", "- source :: setpoint C2; a2-a3") \
                  .replace("- source :: parser branch ab12cd3", "- source :: parser branch ab12cd3, after a5")
    up = uplinks(parse_roadmap(text))
    assert up["a5"] == ["a5", "a2", "a4", "C2"]     # a5 fed a2 (a2's source names it), a2 fed a4 (range), a4 meets C2
    assert up["a3"] == ["a3", "a4", "C2"]


def test_uplink_ignores_evidence_ledger_and_clause_prose():
    text = ROADMAP.replace("- source :: parser branch ab12cd3\n- evidence :: staged diff",
                           "- source :: parser branch ab12cd3\n- evidence :: staged diff, a3") \
                  .replace("- C3 :: date format option settled with the reviewer", "- C3 :: a5 settled with the reviewer")
    up = uplinks(parse_roadmap(text))
    assert up["a3"] == [] and up["a5"] == []


def test_uplink_cycle_terminates():
    text = ROADMAP.replace("- source :: parser branch ab12cd3", "- source :: a3") \
                  .replace("- source :: ledger 2026-09-03", "- source :: a2")
    up = uplinks(parse_roadmap(text))
    assert up["a2"] == [] and up["a3"] == []


def test_no_uplink_flag_for_open_and_done_but_not_signal_or_skip():
    text = ROADMAP.replace("** TODO a5 date format", "** SKIP a5 date format")
    f = flags(parse_roadmap(text))
    assert "a2: no up-link" in f and "a3: no up-link" in f
    assert not any(x.startswith(("a1:", "a4:", "a5:", "a6:", "a7:")) and "up-link" in x for x in f)


def test_done_resting_on_open_action_is_a_flag():
    text = ROADMAP.replace("- source :: README release procedure\n- evidence :: branch x.y.z",
                           "- source :: README release procedure; a2\n- evidence :: branch x.y.z")
    f = flags(parse_roadmap(text))
    assert "a1: done rests on a2 STRT" in f
    assert "a2: done rests on" not in " ".join(f)


def test_unclosable_check_is_a_flag_when_results_are_given():
    rm = parse_roadmap(ROADMAP)
    assert "a3: unclosable check (grep -q PASS traces/parity.log)" in flags(rm, _results(a3="unclosable"))
    assert not any("unclosable" in x for x in flags(rm))


def test_flags_order_clauses_then_actions_in_file_order():
    f = flags(parse_roadmap(ROADMAP), _results(a1="passed", a3="unclosable"))
    assert f == ["C3: no Met by", "a1: check never seen failing", "a2: no up-link", "a3: no up-link",
                 "a3: unclosable check (grep -q PASS traces/parity.log)", "a5: no up-link"]


def test_done_with_pending_check_is_a_violation():
    from praxis.invariants import DONE_WITHOUT_PASSING_CHECK, violations
    from praxis.model import CheckResult
    from praxis.parse import parse_roadmap
    from tests.praxis_helpers import ROADMAP
    rm = parse_roadmap(ROADMAP)
    v = violations(rm, {"a1": CheckResult("pending", 3)})
    assert DONE_WITHOUT_PASSING_CHECK in v["a1"]


def _rm_with_ledger(*entries: str):
    from praxis.parse import parse_roadmap
    from tests.praxis_helpers import ROADMAP
    extra = "".join(f"- L{10 + i} [2026-10-02 Thu 10:0{i} 0a1b2c3d] {t}\n" for i, t in enumerate(entries))
    return parse_roadmap(ROADMAP + extra)


def test_done_action_with_no_failing_gate_or_revert_is_flagged():
    from praxis.invariants import flags
    assert "a1: check never seen failing" in flags(_rm_with_ledger())


def test_failed_gate_result_clears_the_flag():
    from praxis.invariants import flags
    assert "a1: check never seen failing" not in flags(_rm_with_ledger("a1 gate result: failed. not pushed yet."))


def test_revert_clears_the_flag_and_multi_id_entries_count():
    from praxis.invariants import flags
    assert "a1: check never seen failing" not in flags(_rm_with_ledger("a3 a1 reverted to STRT: check pending. running."))


def test_seen_failing_on_clears_the_flag_even_when_passed():
    from praxis.invariants import flags
    assert "a1: check never seen failing" not in flags(
        _rm_with_ledger("a1 gate result: passed. ok. Check seen failing on: the pre-change source."))


def test_passed_gate_without_seen_failing_keeps_the_flag():
    from praxis.invariants import flags
    assert "a1: check never seen failing" in flags(_rm_with_ledger("a1 gate result: passed. ok."))


def test_flag_only_on_done_actions():
    from praxis.invariants import flags
    out = flags(_rm_with_ledger())
    assert not any(f.startswith("a2:") and "never seen failing" in f for f in out)


def test_commits_not_in_repo_flag_lists_each_sha_with_its_places():
    from praxis.invariants import flags
    from praxis.links import Link
    rm = _rm_with_ledger("Recontact: old head deadbee1 gone.")
    action_links = {a.id: [] for a in rm.actions}
    action_links["a2"] = [Link("commit", "deadbee1", "source", False), Link("commit", "ab12cd3", "source", True)]
    entry_links = {"L10": [Link("commit", "deadbee1", "L10", False)]}
    out = flags(rm, None, links=action_links, ledger_links=entry_links)
    assert "commits not in this repo: deadbee1 (a2 source, L10)" in out


def test_no_commit_flag_when_nothing_unresolved_or_unchecked():
    from praxis.invariants import flags
    from praxis.links import Link
    rm = _rm_with_ledger()
    links = {a.id: [] for a in rm.actions}
    links["a2"] = [Link("commit", "ab12cd3", "source", None)]   # not a git repo: unchecked, not flagged
    assert not any(f.startswith("commits not in this repo") for f in flags(rm, None, links=links, ledger_links={}))


def test_commit_flag_skips_declared_and_session_tokens():
    from praxis.links import Link
    text = (ROADMAP.replace("#+PRAXIS: 2", "#+PRAXIS: 4")
            .replace("#+TODO:", "#+NOT_COMMITS: deadbeef\n#+TODO:"))
    rm = parse_roadmap(text)
    links = {a.id: [] for a in rm.actions}
    # deadbeef is declared; 0a1b2c3d is the session of the fixture's stamps; 1234567 is a real miss
    entry_links = {"L1": [Link("commit", "deadbeef", "L1", False), Link("commit", "0a1b2c3d", "L1", False),
                          Link("commit", "1234567", "L1", False)]}
    out = flags(rm, None, links=links, ledger_links=entry_links)
    assert "commits not in this repo: 1234567 (L1)" in out


def test_no_false_done_rests_on_from_trace_name():
    text = ROADMAP.replace("- source :: README release procedure\n- evidence :: branch x.y.z",
                           "- source :: README release procedure; traces/a2-run.log\n- evidence :: branch x.y.z")
    out = flags(parse_roadmap(text), None)
    assert not any(f.startswith("a1: done rests on") for f in out)


# --- the prior of an action: state, flag and count (docs/praxis-spec.md, section 1, Flags) ---

GATE = "- L3 [2026-09-04 Thu] a1 gate result: passed. Tag cut. Against the prior: the tag needed a rebase. Choices not asked for: none.\n"
REFUTED = "- L4 [2026-09-04 Thu] a1 prior resolved: refuted. I expected no rebase.\n"


def _with(*entries: str):
    return parse_roadmap(ROADMAP + "".join(entries))


def _prior_flags(rm) -> list[str]:
    return [f for f in flags(rm) if f.endswith("prior not resolved")]


def test_prior_state_is_none_without_the_new_gate_line():
    rm = parse_roadmap(ROADMAP)
    assert prior_states(rm) == {f"a{i}": None for i in range(1, 8)}
    assert _prior_flags(rm) == []


def test_gate_with_against_the_prior_and_no_verdict_is_unresolved():
    rm = _with(GATE)
    assert prior_states(rm)["a1"] == "unresolved"
    assert _prior_flags(rm) == ["a1: prior not resolved"]


def test_verdict_after_the_gate_resolves():
    rm = _with(GATE, REFUTED)
    assert prior_states(rm)["a1"] == "refuted"
    assert _prior_flags(rm) == []


def test_last_verdict_wins():
    rm = _with(GATE, REFUTED, "- L5 [2026-09-05 Fri] a1 prior resolved: confirmed. On reflection.\n")
    assert prior_states(rm)["a1"] == "confirmed"


def test_not_readable_maps_to_the_json_word():
    rm = _with(GATE, "- L4 [2026-09-04 Thu] a1 prior resolved: not readable. Nothing to compare.\n")
    assert prior_states(rm)["a1"] == "not_readable"
    assert _prior_flags(rm) == []


def test_new_gate_reopens_the_question():
    rm = _with(GATE, REFUTED,
               "- L5 [2026-09-05 Fri] a1 reverted to STRT: check failed. The tag vanished.\n",
               "- L6 [2026-09-05 Fri] a1 gate result: passed. Again. Against the prior: no rebase this time. Choices not asked for: none.\n")
    assert prior_states(rm)["a1"] == "unresolved"
    assert _prior_flags(rm) == ["a1: prior not resolved"]


def test_failed_gate_then_passed_gate_the_last_one_counts():
    rm = _with("- L3 [2026-09-04 Thu] a1 gate result: failed. No tag. Against the prior: the rebase was needed. Choices not asked for: none.\n",
               REFUTED,
               "- L5 [2026-09-05 Fri] a1 gate result: passed. Tag cut. Against the prior: the rebase was needed. Choices not asked for: none.\n")
    assert prior_states(rm)["a1"] == "unresolved"


def test_verdict_with_another_word_does_not_resolve():
    rm = _with(GATE, "- L4 [2026-09-04 Thu] a1 prior resolved: partly. Half of it.\n")
    assert prior_states(rm)["a1"] == "unresolved"
    assert _prior_flags(rm) == ["a1: prior not resolved"]


def test_verdict_without_a_new_gate_counts():
    rm = _with("- L3 [2026-09-04 Thu] a1 prior resolved: confirmed. Given later.\n")
    assert prior_states(rm)["a1"] == "confirmed"
    assert _prior_flags(rm) == []


def test_multi_id_gate_marks_every_id():
    rm = _with("- L3 [2026-09-04 Thu] a1 a2 gate result: passed. Both. Against the prior: a1: x; a2: y. Choices not asked for: none.\n",
               "- L4 [2026-09-04 Thu] a1 prior resolved: confirmed. As said.\n")
    s = prior_states(rm)
    assert s["a1"] == "confirmed" and s["a2"] == "unresolved"


def test_prior_flag_only_on_done_actions():
    rm = _with("- L3 [2026-09-04 Thu] a1 a2 gate result: passed. Both. Against the prior: a1: x; a2: y. Choices not asked for: none.\n")
    assert _prior_flags(rm) == ["a1: prior not resolved"]   # a2 is STRT


def test_prior_flag_sits_after_check_never_seen_failing():
    f = flags(_with(GATE))
    assert f.index("a1: prior not resolved") == f.index("a1: check never seen failing") + 1


def test_summary_counts_priors_of_done_actions():
    zero = {"confirmed": 0, "refuted": 0, "not_readable": 0, "unresolved": 0}
    rm = parse_roadmap(ROADMAP)
    assert summary(rm, violations(rm, None))["priors"] == zero
    rm = _with(GATE)
    assert summary(rm, violations(rm, None))["priors"] == {**zero, "unresolved": 1}
    rm = _with(GATE, REFUTED)
    assert summary(rm, violations(rm, None))["priors"] == {**zero, "refuted": 1}
    # a2 is STRT: its unresolved prior is not counted
    rm = _with("- L3 [2026-09-04 Thu] a1 a2 gate result: passed. Both. Against the prior: a1: x; a2: y. Choices not asked for: none.\n",
               "- L4 [2026-09-04 Thu] a1 prior resolved: confirmed. As said.\n")
    assert summary(rm, violations(rm, None))["priors"] == {**zero, "confirmed": 1}


def test_action_set_done_after_a_pending_gate_that_carried_the_line_is_flagged():
    # `orient` sets DONE with no gate entry of its own: the line of the earlier gate still stands
    text = ROADMAP.replace("** STRT a2 land the new parser", "** DONE a2 land the new parser")
    rm = parse_roadmap(text + "- L3 [2026-09-04 Thu] a2 gate result: pending. CI still running. Against the prior: nothing to read yet. Choices not asked for: none.\n")
    assert prior_states(rm)["a2"] == "unresolved"
    assert "a2: prior not resolved" in flags(rm)


def test_action_set_done_with_no_gate_entry_is_not_flagged():
    text = ROADMAP.replace("** STRT a2 land the new parser", "** DONE a2 land the new parser")
    rm = parse_roadmap(text)
    assert prior_states(rm)["a2"] is None
    assert not any(f.startswith("a2: prior") for f in flags(rm))


# --- the questions posed and how they were answered (docs/praxis-spec.md, section 3, JSON) ---

ASKED = "- L3 [2026-09-04 Thu] a1 gate result: passed. Tag cut. Against the prior: a rebase was needed. Asked: verdict; read. Choices not asked for: none.\n"
ZERO_ASKS = {
    "verdict": {"asked": 0, "answered": 0, "bare": 0},
    "read": {"asked": 0, "answered": 0, "bare": 0, "the_work": 0, "the_summary": 0, "nothing": 0},
    "decision_prior": {"asked": 0, "answered": 0, "open": 0, "confirmed": 0, "refuted": 0,
                       "not_readable": 0, "bare": 0, "superseded": 0},
}
DECISION = "- L3 [2026-09-04 Thu] C1 now says x. Decision prior: fewer reverts by the end of the month. Evidence: L1.\n"


def test_asks_are_all_zero_without_the_new_phrases():
    rm = parse_roadmap(ROADMAP)
    assert asks(rm) == ZERO_ASKS
    assert decision_priors(rm) == []
    assert read_states(rm) == {f"a{i}": None for i in range(1, 8)}


def test_gate_with_asked_counts_the_questions_posed():
    rm = _with(ASKED)
    a = asks(rm)
    assert a["verdict"] == {"asked": 1, "answered": 0, "bare": 0}
    assert a["read"]["asked"] == 1 and a["read"]["answered"] == 0
    assert read_states(rm)["a1"] == "unanswered"


def test_read_answer_after_the_gate():
    rm = _with(ASKED, "- L4 [2026-09-04 Thu] a1 read: the summary. I trusted the tests.\n")
    assert asks(rm)["read"] == {"asked": 1, "answered": 1, "bare": 0, "the_work": 0, "the_summary": 1, "nothing": 0}
    assert read_states(rm)["a1"] == "the_summary"
    assert asks(rm)["verdict"]["answered"] == 0


def test_bare_read_answer():
    rm = _with(ASKED, "- L4 [2026-09-04 Thu] a1 read: nothing.\n")
    r = asks(rm)["read"]
    assert r["nothing"] == 1 and r["bare"] == 1 and read_states(rm)["a1"] == "nothing"


def test_one_entry_answers_both():
    rm = _with(ASKED, "- L4 [2026-09-04 Thu] a1 prior resolved: confirmed. Read: the work. As I said.\n")
    a = asks(rm)
    assert a["verdict"] == {"asked": 1, "answered": 1, "bare": 0}
    assert a["read"]["answered"] == 1 and a["read"]["the_work"] == 1 and a["read"]["bare"] == 0


def test_one_bare_entry_is_bare_for_both():
    rm = _with(ASKED, "- L4 [2026-09-04 Thu] a1 prior resolved: confirmed. Read: nothing.\n")
    a = asks(rm)
    assert a["verdict"]["bare"] == 1 and a["read"]["bare"] == 1


def test_last_read_answer_wins():
    rm = _with(ASKED, "- L4 [2026-09-04 Thu] a1 read: nothing.\n", "- L5 [2026-09-05 Fri] a1 read: the work. I went back to it.\n")
    r = asks(rm)["read"]
    assert r["the_work"] == 1 and r["nothing"] == 0 and r["bare"] == 0


def test_answer_before_the_last_gate_does_not_count():
    rm = _with(ASKED, "- L4 [2026-09-04 Thu] a1 prior resolved: confirmed. Read: the work. Fine.\n",
               "- L5 [2026-09-05 Fri] a1 reverted to STRT: check failed. The tag vanished.\n",
               "- L6 [2026-09-05 Fri] a1 gate result: passed. Again. Against the prior: no rebase. Asked: verdict; read. Choices not asked for: none.\n")
    a = asks(rm)
    assert a["verdict"] == {"asked": 1, "answered": 0, "bare": 0} and a["read"]["answered"] == 0


def test_later_gate_without_asked_drops_the_action():
    rm = _with(ASKED, "- L4 [2026-09-05 Fri] a1 gate result: passed. In a chain. Against the prior: no rebase. Choices not asked for: none.\n")
    assert asks(rm) == ZERO_ASKS and read_states(rm)["a1"] is None


def test_asked_only_read_when_there_is_no_prior():
    rm = _with("- L3 [2026-09-04 Thu] a1 gate result: passed. Tag cut. Asked: read. Choices not asked for: none.\n")
    a = asks(rm)
    assert a["verdict"]["asked"] == 0 and a["read"]["asked"] == 1


def test_not_done_actions_are_not_counted():
    rm = _with("- L3 [2026-09-04 Thu] a2 gate result: passed. Parser in. Against the prior: x. Asked: verdict; read. Choices not asked for: none.\n")
    assert asks(rm) == ZERO_ASKS   # a2 is STRT


def test_quoted_phrases_do_not_count():
    rm = _with("- L3 [2026-09-04 Thu] The phrases `Decision prior:` and `Read: nothing` are new. Evidence: L1.\n",
               "- L4 [2026-09-04 Thu] a1 gate result: passed. The line `Asked: verdict; read.` is new. Choices not asked for: none.\n")
    assert asks(rm) == ZERO_ASKS and decision_priors(rm) == []


def test_decision_prior_open_then_resolved():
    rm = _with(DECISION)
    assert decision_priors(rm) == [{"id": "L3", "date": "2026-09-04", "state": "open", "superseded_by": []}]
    d = asks(rm)["decision_prior"]
    assert d["asked"] == 1 and d["answered"] == 1 and d["open"] == 1
    rm = _with(DECISION, "- L4 [2026-09-30 Wed] L3 prior resolved: refuted. It did not.\n")
    assert decision_priors(rm)[0]["state"] == "refuted"
    d = asks(rm)["decision_prior"]
    assert d["open"] == 0 and d["refuted"] == 1 and d["bare"] == 0


def test_decision_verdicts_last_one_wins_and_bare_is_counted():
    rm = _with(DECISION, "- L4 [2026-09-30 Wed] L3 prior resolved: refuted. It did not.\n",
               "- L5 [2026-10-02 Fri] L3 prior resolved: not readable.\n")
    assert decision_priors(rm)[0]["state"] == "not_readable"
    d = asks(rm)["decision_prior"]
    assert d["not_readable"] == 1 and d["refuted"] == 0 and d["bare"] == 1


def test_decision_prior_not_given():
    rm = _with("- L3 [2026-09-04 Thu] A rule for commits. Decision prior: not given, asked once. Evidence: tacit.\n")
    assert decision_priors(rm)[0]["state"] == "not_given"
    d = asks(rm)["decision_prior"]
    assert d["asked"] == 1 and d["answered"] == 0 and d["open"] == 0


def test_decision_prior_superseded_is_a_fact_beside_the_state():
    rm = _with(DECISION, "- L4 [2026-09-05 Fri] New rule; supersedes the entry of 2026-09-04 (L3), which stood 1 days. Evidence: L3.\n")
    assert decision_priors(rm)[0] == {"id": "L3", "date": "2026-09-04", "state": "open", "superseded_by": ["L4"]}
    d = asks(rm)["decision_prior"]
    assert d["open"] == 1 and d["superseded"] == 1


def test_verdict_on_an_entry_without_a_decision_prior_is_ignored():
    rm = _with("- L3 [2026-09-04 Thu] L1 prior resolved: confirmed.\n")
    assert decision_priors(rm) == [] and asks(rm) == ZERO_ASKS


def test_an_entry_cannot_supersede_itself_or_a_later_one():
    rm = _with("- L3 [2026-09-04 Thu] C1 now says x; supersedes the entry of today (L3); supersedes the entry of tomorrow (L9). Decision prior: fewer reverts. Evidence: L1.\n")
    assert decision_priors(rm)[0]["superseded_by"] == []


def test_summary_carries_asks_and_keeps_priors():
    rm = _with(ASKED)
    s = summary(rm, violations(rm, None))
    assert s["asks"] == asks(rm)
    assert s["priors"] == {"confirmed": 0, "refuted": 0, "not_readable": 0, "unresolved": 1}


def test_the_new_phrases_raise_no_flag():
    rm = _with(ASKED, "- L4 [2026-09-04 Thu] A rule. Decision prior: not given, asked once. Evidence: tacit.\n")
    assert not any("read" in f or "decision" in f or "ask" in f for f in flags(rm))


def test_an_earlier_entry_cannot_supersede_a_later_decision():
    rm = _with("- L3 [2026-09-04 Thu] A note; supersedes the entry of next week (L4). Evidence: L1.\n",
               "- L4 [2026-09-05 Fri] C1 now says x. Decision prior: fewer reverts. Evidence: L1.\n")
    assert decision_priors(rm) == [{"id": "L4", "date": "2026-09-05", "state": "open", "superseded_by": []}]


def test_a_machine_entry_does_not_supersede_a_decision():
    rm = _with(DECISION, "- L4 [2026-09-05 Fri] Recontact: the rule supersedes the entry of 2026-09-04 (L3) in practice.\n")
    assert decision_priors(rm)[0]["superseded_by"] == []


def test_a_decision_prior_not_given_stays_so_after_a_verdict():
    rm = _with("- L3 [2026-09-04 Thu] A rule. Decision prior: not given, asked once. Evidence: tacit.\n",
               "- L4 [2026-09-30 Wed] L3 prior resolved: confirmed. It held.\n")
    assert decision_priors(rm)[0]["state"] == "not_given"
    assert asks(rm)["decision_prior"]["answered"] == 0 and asks(rm)["decision_prior"]["confirmed"] == 0


# --- a61: the rules of a delivery (docs/praxis-spec.md, section 2) ---

from praxis.invariants import rules  # noqa: E402

RULE = "- L3 [2026-09-04 Thu] Rule: every commit names its action. Evidence: tacit.\n"


def test_no_rules_in_a_roadmap_without_the_phrases():
    assert rules(parse_roadmap(ROADMAP)) == []


def test_rule_entries_and_marked_entries_are_listed_in_file_order():
    rm = _with(RULE, "- L4 [2026-09-05 Fri] L1 is a rule: parser first.\n")
    assert rules(rm) == [{"id": "L1", "date": "2026-09-03", "superseded_by": []},
                         {"id": "L3", "date": "2026-09-04", "superseded_by": []}]


def test_rules_are_all_listed_even_when_superseded():
    rm = _with(RULE, "- L4 [2026-09-05 Fri] Rule: commits name the action and the clause; supersedes the entry of 2026-09-04 (L3), which stood 1 days. Evidence: L3.\n",
               "- L5 [2026-09-06 Sat] A detail changes; supersedes the entry of 2026-09-05 (L4) for the clause only. Evidence: L4.\n")
    assert rules(rm) == [{"id": "L3", "date": "2026-09-04", "superseded_by": ["L4"]},
                         {"id": "L4", "date": "2026-09-05", "superseded_by": ["L5"]}]


def test_an_entry_marked_twice_counts_once():
    rm = _with(RULE, "- L4 [2026-09-05 Fri] L3 is a rule: commits.\n", "- L5 [2026-09-05 Fri] L3 is a rule: again.\n")
    assert [r["id"] for r in rules(rm)] == ["L3"]


def test_a_mark_makes_no_rule_of_a_missing_later_or_machine_entry():
    rm = _with("- L3 [2026-09-04 Thu] L9 is a rule: not there.\n",
               "- L4 [2026-09-04 Thu] L5 is a rule: comes later.\n",
               "- L5 [2026-09-05 Fri] A decision. Evidence: tacit.\n",
               "- L6 [2026-09-05 Fri] Recontact: head moved.\n",
               "- L7 [2026-09-05 Fri] L6 is a rule: a machine entry.\n",
               "- L8 [2026-09-05 Fri] L4 is a rule: a mark is not a rule.\n")
    assert rules(rm) == []


def test_a_rule_entry_can_carry_a_decision_prior():
    rm = _with("- L3 [2026-09-04 Thu] Rule: every commit names its action. Decision prior: fewer commits to trace by hand. Evidence: tacit.\n")
    assert [r["id"] for r in rules(rm)] == ["L3"]
    assert decision_priors(rm) == [{"id": "L3", "date": "2026-09-04", "state": "open", "superseded_by": []}]


def test_rules_raise_no_flag():
    assert not any("rule" in f for f in flags(_with(RULE)))
