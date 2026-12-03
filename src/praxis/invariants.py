"""Spec invariants, reported per action so the skill can quote them; clause state; flags."""
from __future__ import annotations
import re
from collections import deque
from .links import Link, mentions
from .phrases import Phrase, decision_prior, entry_kind, parse_phrase, superseded_ids
from .model import CheckResult, Clause, Roadmap

DONE_WITHOUT_PASSING_CHECK = "done_without_passing_check"
DONE_WITHOUT_STAMP = "done_without_stamp"
NO_SOURCE = "no_source"
SKIP_WITHOUT_LEDGER = "skip_without_ledger"
PHANTOM = "phantom"
DANGLING_LINK = "dangling_link"


def violations(roadmap: Roadmap, results: dict[str, CheckResult] | None,
               links: dict[str, list[Link]] | None = None) -> dict[str, list[str]]:
    """Per-action violation codes. `links` (from links.all_links) adds dangling_link when a
    `ledger L<n>` or `traces/` down-link resolves to nothing. An action absent from `results`
    (checks run for a subset) gets no verdict on its check either way."""
    ledger_text = "\n".join(e.text for e in roadmap.ledger)
    out: dict[str, list[str]] = {}
    for a in roadmap.actions:
        codes: list[str] = []
        if a.state == "DONE":
            if not a.check.strip():
                codes.append(DONE_WITHOUT_PASSING_CHECK)
            elif results is not None and a.id in results and results[a.id].result != "passed":
                codes.append(DONE_WITHOUT_PASSING_CHECK)
            if a.done is None:
                codes.append(DONE_WITHOUT_STAMP)
        if a.state in ("DONE", "STRT") and not a.source.strip():
            codes.append(NO_SOURCE)
        if a.state == "SKIP" and not re.search(rf"\b{re.escape(a.id)}\b", ledger_text):
            codes.append(SKIP_WITHOUT_LEDGER)
        if a.state != "SIGNAL" and not a.source.strip():
            codes.append(PHANTOM)
        if links is not None and any(l.dangling for l in links.get(a.id, [])):
            codes.append(DANGLING_LINK)
        out[a.id] = codes
    return out


def clause_met(roadmap: Roadmap, clause: Clause) -> bool:
    return bool(clause.met_by) and all(roadmap.action(i).state == "DONE" for i in clause.met_by)


def fed_by(roadmap: Roadmap) -> dict[str, list[str]]:
    """Per action, the actions its `source` names: what it rests on. A mention in `source` is a
    down-link of this action and so an up-link of the named one (manifest lines 624-627). Only
    `source` counts; `evidence`, ledger text and clause prose are narrative, not structure."""
    ids = {a.id for a in roadmap.actions}
    return {a.id: [m for m in mentions(a.source) if m in ids and m != a.id] for a in roadmap.actions}


def uplinks(roadmap: Roadmap) -> dict[str, list[str]]:
    """Per action, the shortest path to a clause: `[a1, a4, a5, C1]` reads a1 fed a4, a4 fed a5,
    a5 meets C1 (`Met by:`). Empty when no path exists. Derived on every call, never written."""
    rests_on = fed_by(roadmap)
    feeds: dict[str, list[str]] = {a.id: [] for a in roadmap.actions}
    for aid, deps in rests_on.items():
        for d in deps:
            feeds[d].append(aid)
    out: dict[str, list[str]] = {}
    for a in roadmap.actions:
        parent: dict[str, str | None] = {a.id: None}
        queue, path = deque([a.id]), []
        while queue:
            x = queue.popleft()
            clauses = roadmap.clauses_of(x)
            if clauses:
                path = [clauses[0]]
                while x is not None:
                    path.insert(0, x)
                    x = parent[x]
                break
            for y in feeds[x]:
                if y not in parent:
                    parent[y] = x
                    queue.append(y)
        out[a.id] = path
    return out


def seen_failing(roadmap: Roadmap) -> set[str]:
    """Actions some ledger entry has seen fail: a gate result or revert with a result other than
    passed, or a gate result carrying `Check seen failing on:` (docs/praxis-spec.md, section 1, Flags)."""
    out: set[str] = set()
    for e in roadmap.ledger:
        p = parse_phrase(e.text)
        if p.kind == "revert" or (p.kind == "gate" and (p.result != "passed" or p.seen_failing)):
            out.update(p.ids)
    return out


def prior_states(roadmap: Roadmap) -> dict[str, str | None]:
    """Per action, where its prior stands (docs/praxis-spec.md, section 1, Flags): `unresolved` when
    the last `gate result:` entry carrying `Against the prior:` is followed by no `prior resolved:`
    entry naming the action; the verdict of the last such entry otherwise (`not readable` reads
    `not_readable`); None when no entry of either kind names it. A verdict written before that gate
    entry does not count: a new gate reopens the question. Derived on every call, never written."""
    gate_at: dict[str, int] = {}
    verdict: dict[str, tuple[int, str]] = {}
    for i, e in enumerate(roadmap.ledger):
        p = parse_phrase(e.text)
        if p.kind == "gate" and p.against_prior:
            gate_at.update((aid, i) for aid in p.ids)
        elif p.kind == "prior_resolved":
            verdict.update((aid, (i, p.verdict.replace(" ", "_"))) for aid in p.ids)
    out: dict[str, str | None] = {}
    for a in roadmap.actions:
        at, said = gate_at.get(a.id), verdict.get(a.id)
        if said is not None and (at is None or said[0] > at):
            out[a.id] = said[1]
        else:
            out[a.id] = "unresolved" if at is not None else None
    return out


def _gate_answers(roadmap: Roadmap) -> dict[str, tuple[Phrase, Phrase | None, Phrase | None]]:
    """Per action a gate entry names: its last gate entry, and the signer's last verdict and last
    word on what was read written after it. A new gate reopens both questions."""
    out: dict[str, tuple[Phrase, Phrase | None, Phrase | None]] = {}
    for e in roadmap.ledger:
        p = parse_phrase(e.text)
        for aid in p.ids:
            if p.kind == "gate":
                out[aid] = (p, None, None)
            elif aid in out and p.kind == "prior_resolved":
                out[aid] = (out[aid][0], p, p if p.read else out[aid][2])
            elif aid in out and p.kind == "read":
                out[aid] = (out[aid][0], out[aid][1], p)
    return out


def _read_word(p: Phrase) -> str:
    return p.read.replace(" ", "_")


def read_states(roadmap: Roadmap) -> dict[str, str | None]:
    """Per action, what the signer said they read (docs/praxis-spec.md, section 3, JSON): None when
    its last gate entry does not carry `Asked:` with `read`; `unanswered` when it does and no answer
    follows; otherwise the last answer, `the_work`, `the_summary` or `nothing`."""
    answers = _gate_answers(roadmap)
    out: dict[str, str | None] = {}
    for a in roadmap.actions:
        gate, _, read = answers.get(a.id, (None, None, None))
        out[a.id] = None if gate is None or "read" not in gate.asked else (_read_word(read) if read else "unanswered")
    return out


def decision_priors(roadmap: Roadmap) -> list[dict]:
    """The rows of `_decision_rows`, as the JSON document carries them."""
    return [{k: v for k, v in r.items() if not k.startswith("_")} for r in _decision_rows(roadmap)]


def _decision_rows(roadmap: Roadmap) -> list[dict]:
    """The signer entries that carry `Decision prior:`, in file order: `not_given` when it was asked
    and left unanswered, otherwise `open` or the verdict of the last `L<n> prior resolved:` entry
    after it. `superseded_by` lists the later signer entries that say they supersede it: a fact
    beside the state, not a state."""
    out, bare = [], set()
    for i, e in enumerate(roadmap.ledger):
        given = decision_prior(e.text)
        if given is None:
            continue
        state, later = ("open" if given == "given" else "not_given"), roadmap.ledger[i + 1:]
        by = [l.id for l in later if entry_kind(l.text) == "signer" and e.id in superseded_ids(l.text)]
        if state == "open":
            for l in later:
                p = parse_phrase(l.text)
                if p.kind == "decision_resolved" and p.entry == e.id:
                    state = p.verdict.replace(" ", "_")
                    bare.discard(e.id)
                    if p.bare:
                        bare.add(e.id)
        out.append({"id": e.id, "date": e.stamp.date, "state": state, "superseded_by": by, "_bare": e.id in bare})
    return out


def rules(roadmap: Roadmap) -> list[dict]:
    """The rules of the delivery, in file order (docs/praxis-spec.md, section 2): the signer entries
    that open with `Rule:`, and those an `L<n> is a rule:` entry written after them names. None is
    ever dropped: `superseded_by` lists the later signer entries that say they supersede it, in
    whole or in part, and the reader sees the rule with what changed it."""
    kinds = [parse_phrase(e.text) for e in roadmap.ledger]
    at = {e.id: i for i, e in enumerate(roadmap.ledger)}
    ruled = {e.id for e, p in zip(roadmap.ledger, kinds) if p.kind == "rule"}
    for i, p in enumerate(kinds):
        j = at.get(p.entry) if p.kind == "rule_mark" else None
        if j is not None and j < i and kinds[j].kind != "rule_mark" and entry_kind(roadmap.ledger[j].text) == "signer":
            ruled.add(p.entry)
    out = []
    for i, e in enumerate(roadmap.ledger):
        if e.id in ruled:
            by = [l.id for l in roadmap.ledger[i + 1:] if entry_kind(l.text) == "signer" and e.id in superseded_ids(l.text)]
            out.append({"id": e.id, "date": e.stamp.date, "superseded_by": by})
    return out


def asks(roadmap: Roadmap) -> dict:
    """How often each question was posed and how it was answered (docs/praxis-spec.md, section 3,
    JSON). `verdict` and `read` count the DONE actions whose last gate entry carries `Asked:` with
    that token; `decision_prior` counts the entries carrying `Decision prior:`. Derived, never written."""
    answers = _gate_answers(roadmap)
    verdict = {"asked": 0, "answered": 0, "bare": 0}
    read = {"asked": 0, "answered": 0, "bare": 0, "the_work": 0, "the_summary": 0, "nothing": 0}
    for a in roadmap.actions:
        if a.state != "DONE" or a.id not in answers:
            continue
        gate, said, seen = answers[a.id]
        if "verdict" in gate.asked:
            verdict["asked"] += 1
            verdict["answered"] += said is not None
            verdict["bare"] += bool(said and said.bare)
        if "read" in gate.asked:
            read["asked"] += 1
            read["answered"] += seen is not None
            read["bare"] += bool(seen and seen.bare)
            if seen:
                read[_read_word(seen)] += 1
    rows = _decision_rows(roadmap)
    given = [r for r in rows if r["state"] != "not_given"]
    decision = {"asked": len(rows), "answered": len(given)}
    decision.update({k: sum(r["state"] == k for r in given) for k in ("open", "confirmed", "refuted", "not_readable")})
    decision["bare"] = sum(r["_bare"] for r in given)
    decision["superseded"] = sum(bool(r["superseded_by"]) for r in given)
    return {"verdict": verdict, "read": read, "decision_prior": decision}


def flags(roadmap: Roadmap, results: dict[str, CheckResult] | None = None,
          recontact: dict | None = None, links: dict[str, list[Link]] | None = None,
          ledger_links: dict[str, list[Link]] | None = None, work: list[str] | None = None) -> list[str]:
    """Reported, not violations. Clauses first, then actions in file order: no up-link (TODO, STRT,
    DONE only; a SIGNAL has formed no intent yet, a SKIP is retired), a DONE action resting on an
    action that is not DONE, a DONE action whose prior the signer has not resolved, an unclosable
    check (when results are given), a stamp with no session."""
    out = [f"{c.id}: no Met by" for c in roadmap.clauses if not c.met_by]
    up, rests_on, seen = uplinks(roadmap), fed_by(roadmap), seen_failing(roadmap)
    priors = prior_states(roadmap)
    for a in roadmap.actions:
        if a.state in ("TODO", "STRT", "DONE") and not up[a.id]:
            out.append(f"{a.id}: no up-link")
        if a.state == "DONE":
            out += [f"{a.id}: done rests on {d} {roadmap.action(d).state}"
                    for d in rests_on[a.id] if roadmap.action(d).state != "DONE"]
        if a.state == "DONE" and a.id not in seen:
            out.append(f"{a.id}: check never seen failing")
        if a.state == "DONE" and priors[a.id] == "unresolved":
            out.append(f"{a.id}: prior not resolved")
        if results is not None and a.id in results and results[a.id].result == "unclosable":
            out.append(f"{a.id}: unclosable check ({a.check})")
        if a.done is not None and a.done.session is None:
            out.append(f"{a.id}: done stamp has no session")
    # tokens declared in #+NOT_COMMITS:, and the sessions of the file's own stamps, are not commits
    skip = set(roadmap.header.not_commits)
    skip |= {e.stamp.session for e in roadmap.ledger if e.stamp.session}
    skip |= {a.done.session for a in roadmap.actions if a.done is not None and a.done.session}
    places: dict[str, list[str]] = {}
    for a in roadmap.actions:
        for l in (links or {}).get(a.id, []):
            if l.kind == "commit" and l.resolved is False and l.ref not in skip:
                places.setdefault(l.ref, []).append(f"{a.id} {l.field}")
    for e in roadmap.ledger:
        for l in (ledger_links or {}).get(e.id, []):
            if l.kind == "commit" and l.resolved is False and l.ref not in skip:
                places.setdefault(l.ref, []).append(e.id)
    if places:
        out.append("commits not in this repo: " + ", ".join(f"{sha} ({', '.join(where)})" for sha, where in places.items()))
    if work and roadmap.ledger:
        last = roadmap.ledger[-1]
        out.append(f"work since {last.id}: {len(work)} files changed after its stamp ({', '.join(work[:3])})")
    if recontact is not None and recontact["exit"] != 0:
        out += [f"recontact: {line}" for line in recontact["lines"]] or [f"recontact: exit {recontact['exit']}"]
    return out


def summary(roadmap: Roadmap, viol: dict[str, list[str]]) -> dict:
    states = [a.state for a in roadmap.actions]
    priors = prior_states(roadmap)
    said = [priors[a.id] for a in roadmap.actions if a.state == "DONE"]
    return {
        "done": states.count("DONE"),
        "open": states.count("TODO") + states.count("STRT"),
        "signal": states.count("SIGNAL"),
        "clauses": len(roadmap.clauses),
        "clauses_met": sum(1 for c in roadmap.clauses if clause_met(roadmap, c)),
        "violations": sum(len(c) for c in viol.values()),
        "phantoms": sum(1 for c in viol.values() if PHANTOM in c),
        "priors": {k: said.count(k) for k in ("confirmed", "refuted", "not_readable", "unresolved")},
        "asks": asks(roadmap),
    }
