from praxis.phrases import Phrase, entry_kind, parse_phrase


def test_started_single_id_with_stepwise_and_prior():
    p = parse_phrase("a3 started: fit the curve. Stepwise: parse the data; choose the scale; overlay. Prior: defaults miss. Regulates against: x. Tacit: none.")
    assert p.kind == "started" and p.ids == ("a3",)
    assert p.stepwise == ("parse the data", "choose the scale", "overlay")
    assert p.result is None and p.under is None


def test_started_without_stepwise():
    p = parse_phrase("a9 started: bump pyproject. Prior: green. Regulates against: y. Tacit: none.")
    assert p.kind == "started" and p.stepwise is None


def test_started_under_names_entry():
    p = parse_phrase("a1 started under L6: bump the runtime. Prior: lock resolves. Regulates against: z. Tacit: L6.")
    assert p.kind == "started_under" and p.ids == ("a1",) and p.under == "L6"


def test_gate_result_several_ids_and_result():
    p = parse_phrase("a1 a2 a10 a5 gate result: failed. Merges committed locally; nothing pushed.")
    assert p.kind == "gate" and p.ids == ("a1", "a2", "a10", "a5") and p.result == "failed"
    assert p.seen_failing is False


def test_gate_result_seen_failing():
    p = parse_phrase("a8 gate result: passed. Suite passed. Check seen failing on: the pre-change source.")
    assert p.kind == "gate" and p.result == "passed" and p.seen_failing is True


def test_revert_several_ids_pending():
    p = parse_phrase("a1 a2 a5 a6 a7 a10 reverted to STRT: check pending, CI run still going.")
    assert p.kind == "revert" and len(p.ids) == 6 and p.result == "pending"


def test_revert_old_single_form_still_parses():
    p = parse_phrase("a3 reverted to STRT: check failed.")
    assert p.kind == "revert" and p.ids == ("a3",) and p.result == "failed"


def test_recontact_plain_and_for():
    assert parse_phrase("Recontact: origin/x.y.z moved.").kind == "recontact"
    p = parse_phrase("Recontact for a16: CI run on x.y.z.")
    assert p.kind == "recontact" and p.ids == ("a16",)


def test_chain_stop_and_auth():
    p = parse_phrase("Chain stopped under L6 at a6: check failed after 1 of 5 gate runs.")
    assert p.kind == "chain_stop" and p.under == "L6" and p.ids == ("a6",)
    q = parse_phrase("Chained act authorized: a1 a2 a4. a1: intent; prior: x. Cap: 12 turns.")
    assert q.kind == "chain_auth" and q.ids == ("a1", "a2", "a4")


def test_correction_orient_inside_prior_case_closed():
    assert parse_phrase("Correction to L5: the hash reads abc1234.").kind == "correction"
    assert parse_phrase("Orient inside act a14: a5 set DONE.").kind == "orient_inside"
    assert parse_phrase("Registered prior at init: upgrade the runtime.").kind == "prior"
    assert parse_phrase("Case against the prior given: no comparison test. Signer: revised.").kind == "case"
    assert parse_phrase("Closed: setpoint met. Evidence: a1.").kind == "closed"


def test_decide_entry_is_other():
    p = parse_phrase("Signer's decision in these words: \"keep the current format\". Supersedes L5.")
    assert p.kind == "other" and p.ids == ()


def test_entry_kind_partition():
    machine = ["Recontact: x", "Recontact for a2: x", "a1 a2 reverted to STRT: check failed. y",
               "a4 gate result: passed. z", "Chain stopped under L3 at a2: cap.", "Correction to L5: x",
               "Orient inside act a1: y", "a1 started under L2: x. Prior: y."]
    signer = ["Registered prior at init: x", "Case against the prior given: x. Signer: kept.",
              "a1 started: x. Prior: y. Regulates against: z. Tacit: none.",
              "Chained act authorized: a1 a2",
              "Closed: setpoint met.", "Signer decided to add C7.", "Decisione del signer: rinviare."]
    assert all(entry_kind(t) == "machine" for t in machine)
    assert all(entry_kind(t) == "signer" for t in signer)


def test_malformed_started_with_several_ids_is_signer_and_does_not_crash():
    p = parse_phrase("a1 a2 started: two at once. Prior: none.")
    assert p.kind == "started" and p.ids == ("a1", "a2")
    assert entry_kind("a1 a2 started: two at once.") == "signer"


def test_stepwise_separator_is_semicolon_and_trailing_period_dropped():
    p = parse_phrase("a4 started: merge. Stepwise: rename; other changes; new modules; commit. Prior: smooth.")
    assert p.stepwise == ("rename", "other changes", "new modules", "commit")


# ---- a48 L117-2: `started under` is a machine entry ----

def test_started_under_is_machine():
    from praxis.phrases import entry_kind
    assert entry_kind("a3 started under L4: x. Prior: y.") == "machine"
    assert entry_kind("a3 started: x. Prior: y.") == "signer"
    assert parse_phrase("a3 started under L4: x").kind == "started_under"   # the kind logos can see is unchanged


def test_prior_resolved_one_and_several_ids():
    p = parse_phrase("a3 prior resolved: refuted. Simpler was not better.")
    assert p.kind == "prior_resolved" and p.ids == ("a3",) and p.verdict == "refuted"
    q = parse_phrase("a3 a4 prior resolved: not readable. The page was never served.")
    assert q.ids == ("a3", "a4") and q.verdict == "not readable"
    assert parse_phrase("a9 prior resolved: confirmed.").verdict == "confirmed"


def test_prior_resolved_is_a_signer_entry():
    assert entry_kind("a3 prior resolved: confirmed. As expected.") == "signer"
    assert parse_phrase("a3 prior resolved: confirmed. As expected.").kind == "prior_resolved"


def test_prior_resolved_with_another_word_is_not_a_resolution():
    for t in ("a3 prior resolved: Confirmed.", "a3 prior resolved: partly.", "a3 prior resolved"):
        p = parse_phrase(t)
        assert p.kind == "other" and p.verdict is None


def test_gate_result_carries_against_the_prior():
    p = parse_phrase("a8 gate result: passed. Suite passed. Against the prior: the import was the slow part. Choices not asked for: none.")
    assert p.kind == "gate" and p.against_prior is True
    assert parse_phrase("a8 gate result: passed. Suite passed.").against_prior is False


def test_against_the_prior_outside_a_gate_entry_is_not_read():
    assert parse_phrase("Against the prior: nothing.").against_prior is False
    assert parse_phrase("a3 started: x. Prior: y. Regulates against: z. Tacit: none.").against_prior is False


# --- what was asked, what was read, the prior of a decision (docs/praxis-spec.md, section 2) ---

from praxis.phrases import decision_prior, superseded_ids


def test_gate_result_carries_the_questions_asked():
    p = parse_phrase("a8 gate result: passed. Done. Against the prior: x. Asked: verdict; read. Choices not asked for: none.")
    assert p.asked == ("verdict", "read")
    assert parse_phrase("a8 gate result: passed. Done. Asked: read. Choices not asked for: none.").asked == ("read",)
    assert parse_phrase("a8 gate result: passed. Done. Choices not asked for: none.").asked == ()


def test_asked_in_backticks_or_outside_a_gate_is_not_read():
    assert parse_phrase("a8 gate result: passed. The line `Asked: read.` is new. Choices not asked for: none.").asked == ()
    assert parse_phrase("Asked: read.").asked == ()
    assert parse_phrase("a8 gate result: passed. Asked: nothing of the kind. Choices not asked for: none.").asked == ()


def test_read_entry_and_its_three_values():
    p = parse_phrase("a3 read: the summary. I trusted the tests.")
    assert p.kind == "read" and p.ids == ("a3",) and p.read == "the summary" and p.bare is False
    q = parse_phrase("a3 a4 read: the work.")
    assert q.ids == ("a3", "a4") and q.read == "the work" and q.bare is True
    assert parse_phrase("a3 read: nothing.").read == "nothing"
    assert entry_kind("a3 read: nothing.") == "signer"


def test_read_with_another_value_is_not_a_read_entry():
    for t in ("a3 read: The work.", "a3 read: half of it.", "a3 read"):
        assert parse_phrase(t).kind == "other" and parse_phrase(t).read is None


def test_verdict_and_read_in_one_entry():
    p = parse_phrase("a3 prior resolved: confirmed. Read: the summary. It went as I said.")
    assert p.kind == "prior_resolved" and p.verdict == "confirmed" and p.read == "the summary" and p.bare is False
    q = parse_phrase("a3 prior resolved: refuted. Read: nothing.")
    assert q.read == "nothing" and q.bare is True
    assert parse_phrase("a3 prior resolved: confirmed.").bare is True
    assert parse_phrase("a3 prior resolved: confirmed. As expected.").bare is False
    assert parse_phrase("a3 prior resolved: confirmed. The field `Read: nothing` is new.").read is None


def test_decision_verdict_names_a_ledger_entry():
    p = parse_phrase("L200 prior resolved: not readable. Too early.")
    assert p.kind == "decision_resolved" and p.entry == "L200" and p.verdict == "not readable" and p.bare is False
    assert parse_phrase("L200 prior resolved: confirmed.").bare is True
    assert entry_kind("L200 prior resolved: confirmed.") == "signer"
    assert parse_phrase("L200 prior resolved: maybe.").kind == "other"
    assert parse_phrase("a3 prior resolved: confirmed.").entry is None


def test_decision_prior_given_not_given_and_quoted():
    assert decision_prior("C1 now says x. Decision prior: fewer reverts by the end of the month. Evidence: L3.") == "given"
    assert decision_prior("A rule. Decision prior: not given, asked once. Evidence: tacit.") == "not_given"
    assert decision_prior("The phrase `Decision prior:` is new. Evidence: L3.") is None
    assert decision_prior("The form `Decision prior: not given, asked once.` is new. Evidence: L3.") is None
    assert decision_prior("Nothing here. Evidence: L3.") is None
    assert decision_prior("a3 started: x. Prior: y. Decision prior: z. Regulates against: w. Tacit: none.") is None
    assert decision_prior("a3 gate result: passed. Decision prior: z. Choices not asked for: none.") is None


def test_superseded_ids():
    assert superseded_ids("New rule; supersedes the entry of 2026-11-04 (L4), which stood 23 days.") == ("L4",)
    assert superseded_ids("Supersedes la voce del 2026-11-04 (L4) per il solo commit, e la voce del 2026-11-12 (L22) al punto undici.") == ("L4",)
    assert superseded_ids("supersedes the entry of 2026-11-04 (L4); supersedes the entry of 2026-11-12 (L22).") == ("L4", "L22")
    assert superseded_ids("It supersedes nothing. See the trace (L9).") == ()
    assert superseded_ids("No such word (L4).") == ()


def test_decision_prior_words_that_begin_with_not_given_are_an_answer():
    assert decision_prior("A rule. Decision prior: not given the season, I expect fewer reverts. Evidence: L3.") == "given"
    assert decision_prior("A rule. Decision prior: not given, asked once. Evidence: L3.") == "not_given"


# --- a61: rules ---

def test_rule_entry_and_rule_mark():
    p = parse_phrase("Rule: every commit names its action. Parole del firmatario: \"regola: …\". Evidence: tacit.")
    assert p.kind == "rule" and entry_kind("Rule: x.") == "signer"
    q = parse_phrase("L27 is a rule: how commits are made in this delivery.")
    assert q.kind == "rule_mark" and q.entry == "L27" and entry_kind("L27 is a rule: x.") == "signer"


def test_rule_only_at_the_start_of_an_entry():
    for t in ("A decision. Rule: not here.", "The phrase `Rule:` is new.", "Rules: plural.", "L27 is a ruler: no.", "a3 is a rule: no."):
        assert parse_phrase(t).kind == "other"
