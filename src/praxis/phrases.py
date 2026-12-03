"""The fixed phrases the skill writes into the ledger, as a grammar the CLI can read.

docs/praxis-spec.md, section 2. The content after a phrase is prose in the project's language;
only the phrase, the ids it names, the check result, the verdict on a prior or what was read that
it carries, and the `Stepwise:` / `Check seen failing on:` / `Against the prior:` / `Asked:` /
`Read:` / `Decision prior:` markers and the `supersedes … (L<n>)` references are read here. An entry's kind (signer or machine) is
decided by the phrase alone, never by the content.
"""
from __future__ import annotations
import re
from dataclasses import dataclass

RESULT_WORDS = "passed|failed|absent|unclosable|timeout|pending"
_IDS = r"(?P<ids>a\d+(?: a\d+)*)"
_STARTED_RE = re.compile(rf"^{_IDS} started(?: under (?P<under>L\d+))?:")
_GATE_RE = re.compile(rf"^{_IDS} gate result: (?P<result>{RESULT_WORDS})\b")
_REVERT_RE = re.compile(rf"^{_IDS} reverted to STRT: check (?P<result>{RESULT_WORDS})\b")
_RECONTACT_RE = re.compile(rf"^Recontact(?: for {_IDS})?:")
_CHAIN_STOP_RE = re.compile(r"^Chain stopped under (?P<under>L\d+) at (?P<ids>a\d+):")
_CHAIN_AUTH_RE = re.compile(rf"^Chained act authorized: {_IDS}")
_CORRECTION_RE = re.compile(r"^Correction to L\d+:")
_ORIENT_INSIDE_RE = re.compile(rf"^Orient inside act(?: {_IDS})?:")
_PRIOR_RE = re.compile(r"^Registered prior at init:")
_CASE_RE = re.compile(r"^Case against the prior given:")
_CLOSED_RE = re.compile(r"^Closed: setpoint met\.")
_RULE_RE = re.compile(r"^Rule: ")
_RULE_MARK_RE = re.compile(r"^(?P<entry>L\d+) is a rule: ")
_STEPWISE_RE = re.compile(r"\bStepwise: (?P<steps>.*?)\.?\s+Prior:")
_SEEN_FAILING_RE = re.compile(r"\bCheck seen failing on:")
_AGAINST_PRIOR_RE = re.compile(r"\bAgainst the prior:")
VERDICT_WORDS = "confirmed|refuted|not readable"
_PRIOR_RESOLVED_RE = re.compile(rf"^{_IDS} prior resolved: (?P<verdict>{VERDICT_WORDS})\b")
_DECISION_RESOLVED_RE = re.compile(rf"^(?P<entry>L\d+) prior resolved: (?P<verdict>{VERDICT_WORDS})\b")
READ_WORDS = "the work|the summary|nothing"
_READ_RE = re.compile(rf"^{_IDS} read: (?P<read>{READ_WORDS})\b")
# the three markers below are not read right after a backtick: prose names them only in backticks
_READ_IN_RE = re.compile(rf"(?<!`)\bRead: (?P<read>{READ_WORDS})\b")
_ASKED_RE = re.compile(r"(?<!`)\bAsked: (?P<asks>[a-z]+(?:; [a-z]+)*)\.")
_DECISION_PRIOR_RE = re.compile(r"(?<!`)\bDecision prior:(?P<rest>.*)", re.DOTALL)
_SUPERSEDES_RE = re.compile(r"\bsupersedes\b[^.;()]*\((L\d+)\)", re.IGNORECASE)
ASK_TOKENS = ("verdict", "read")
_SOME_IDS = r"a\d+(?: a\d+)*"
_FIXED_PARTS_RE = re.compile(rf"^(?:{_SOME_IDS}|L\d+) prior resolved: (?:{VERDICT_WORDS})|^{_SOME_IDS} read: (?:{READ_WORDS})"
                             rf"|(?<!`)\bRead: (?:{READ_WORDS})")

MACHINE_KINDS = frozenset({"recontact", "revert", "gate", "chain_stop", "correction", "orient_inside",
                           "started_under"})   # a chain copies the authorization's intent and prior: no new word of the signer


@dataclass(frozen=True)
class Phrase:
    kind: str
    ids: tuple[str, ...] = ()
    result: str | None = None
    seen_failing: bool = False
    stepwise: tuple[str, ...] | None = None
    under: str | None = None
    verdict: str | None = None       # `prior resolved:` only: confirmed, refuted or not readable
    against_prior: bool = False      # `gate result:` only: the entry carries `Against the prior:`
    asked: tuple[str, ...] = ()      # `gate result:` only: the questions of `Asked:`, verdict and read
    read: str | None = None          # `read:` and `prior resolved:`: the work, the summary or nothing
    entry: str | None = None         # the verdict on a decision: the L<n> it resolves
    bare: bool = False               # an answer of the signer with no word beyond the fixed phrases


def _bare(text: str) -> bool:
    return not _FIXED_PARTS_RE.sub("", text).replace(".", "").strip()


def _asked(text: str) -> tuple[str, ...]:
    m = _ASKED_RE.search(text)
    tokens = tuple(m.group("asks").split("; ")) if m else ()
    return tokens if all(t in ASK_TOKENS for t in tokens) else ()


def _ids(m: re.Match) -> tuple[str, ...]:
    raw = m.groupdict().get("ids")
    return tuple(raw.split()) if raw else ()


def parse_phrase(text: str) -> Phrase:
    t = text.strip()
    if m := _STARTED_RE.match(t):
        steps = None
        if sm := _STEPWISE_RE.search(t):
            steps = tuple(s.strip().rstrip(".") for s in sm.group("steps").split(";") if s.strip())
        kind = "started_under" if m.group("under") else "started"
        return Phrase(kind, _ids(m), stepwise=steps, under=m.group("under"))
    if m := _GATE_RE.match(t):
        return Phrase("gate", _ids(m), m.group("result"), bool(_SEEN_FAILING_RE.search(t)),
                      against_prior=bool(_AGAINST_PRIOR_RE.search(t)), asked=_asked(t))
    if m := _PRIOR_RESOLVED_RE.match(t):   # the signer's verdict: not a machine kind
        rm = _READ_IN_RE.search(t)
        return Phrase("prior_resolved", _ids(m), verdict=m.group("verdict"),
                      read=rm.group("read") if rm else None, bare=_bare(t))
    if m := _DECISION_RESOLVED_RE.match(t):
        return Phrase("decision_resolved", verdict=m.group("verdict"), entry=m.group("entry"), bare=_bare(t))
    if m := _READ_RE.match(t):
        return Phrase("read", _ids(m), read=m.group("read"), bare=_bare(t))
    if m := _REVERT_RE.match(t):
        return Phrase("revert", _ids(m), m.group("result"))
    if m := _RECONTACT_RE.match(t):
        return Phrase("recontact", _ids(m))
    if m := _CHAIN_STOP_RE.match(t):
        return Phrase("chain_stop", _ids(m), under=m.group("under"))
    if m := _CHAIN_AUTH_RE.match(t):
        return Phrase("chain_auth", _ids(m))
    if _CORRECTION_RE.match(t):
        return Phrase("correction")
    if m := _ORIENT_INSIDE_RE.match(t):
        return Phrase("orient_inside", _ids(m))
    if _PRIOR_RE.match(t):
        return Phrase("prior")
    if _CASE_RE.match(t):
        return Phrase("case")
    if _CLOSED_RE.match(t):
        return Phrase("closed")
    if _RULE_RE.match(t):   # a decision that holds for the whole delivery and roadmap
        return Phrase("rule")
    if m := _RULE_MARK_RE.match(t):   # an entry already written, marked as a rule by a later one
        return Phrase("rule_mark", entry=m.group("entry"))
    return Phrase("other")


def entry_kind(text: str) -> str:
    """`machine` for the phrases orient, act's gate and a chain write about what they saw;
    `signer` for everything else, decide entries included (they have no fixed prefix)."""
    return "machine" if parse_phrase(text).kind in MACHINE_KINDS else "signer"


def decision_prior(text: str) -> str | None:
    """`given` or `not_given` for a signer entry that carries `Decision prior:` outside backticks,
    None otherwise. A `started:` line never carries one: its `Prior:` is the prior of an action."""
    p = parse_phrase(text)
    if p.kind in MACHINE_KINDS or p.kind == "started":
        return None
    m = _DECISION_PRIOR_RE.search(text)
    if not m:
        return None
    return "not_given" if m.group("rest").lstrip().startswith("not given, asked once") else "given"


def superseded_ids(text: str) -> tuple[str, ...]:
    """The entries this text says it supersedes: one id per `supersedes … (L<n>)`, where nothing
    but plain words stands between the word and the parenthesis."""
    return tuple(m.group(1) for m in _SUPERSEDES_RE.finditer(text))
