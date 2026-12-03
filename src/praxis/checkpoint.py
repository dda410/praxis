"""The mechanical half of the manifest's checkpoint document (docs/praxis-spec.md, section 3):
ledger entries grouped under the clause or action they mention, latest first, signer entries
before machine entries, with markers where the text claims a supersession or a stepwise act,
and a last block that counts the questions posed to the signer and how they were answered.
The supersession relation is read only for the priors of decisions (`supersedes … (L<n>)`);
everywhere else it is prose and is left to the chronicler. Printed, never written."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from datetime import date
from .links import mentions
from .model import Stamp
from .phrases import entry_kind, parse_phrase
from .render import BOLD, DIM, GLYPHS, RESET, format_stamp

_SUPERSEDES_RE = re.compile(r"supersedes the entry|overtakes", re.IGNORECASE)
_STEPWISE_RE = re.compile(r"\bis stepwise:")


@dataclass
class Block:
    id: str
    head: str
    entries: list[dict] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)   # the `asks` block: counts, printed as they are


def _markers(e: dict) -> list[str]:
    out = []
    if _SUPERSEDES_RE.search(e["text"]):
        out.append("supersedes")
    if _STEPWISE_RE.search(e["text"]) or parse_phrase(e["text"]).stepwise:
        out.append("stepwise")
    return out


def _order(entries: list[dict]) -> list[dict]:
    """Latest first within kind; signer entries before machine entries."""
    latest = list(reversed(entries))
    return [e for e in latest if e["kind"] == "signer"] + [e for e in latest if e["kind"] == "machine"]


def _asks_lines(doc: dict, today: date) -> list[str]:
    """One line per question with how often it was posed and how it was answered, then the priors
    of decisions still open, oldest first, each with its age. Empty when no question was posed."""
    a = doc["summary"]["asks"]
    if not any(q["asked"] for q in a.values()):
        return []
    v, r, d = a["verdict"], a["read"], a["decision_prior"]
    lines = [
        f"verdict         asked {v['asked']}  answered {v['answered']}  bare {v['bare']}",
        f"read            asked {r['asked']}  answered {r['answered']}  bare {r['bare']}"
        f"  the work {r['the_work']}  the summary {r['the_summary']}  nothing {r['nothing']}",
        f"decision prior  asked {d['asked']}  answered {d['answered']}  bare {d['bare']}  open {d['open']}"
        f"  confirmed {d['confirmed']}  refuted {d['refuted']}  not readable {d['not_readable']}  superseded {d['superseded']}",
    ]
    for p in doc["decision_priors"]:
        if p["state"] == "open":
            age = (today - date.fromisoformat(p["date"])).days
            by = f"  superseded by {' '.join(p['superseded_by'])}" if p["superseded_by"] else ""
            lines.append(f"  {p['id']}  open  {age} days{by}")
    return lines


def build_checkpoint(doc: dict, today: date | None = None) -> list[Block]:
    ledger = [{**e, "kind": e.get("kind") or entry_kind(e["text"]), "markers": _markers(e)} for e in doc["ledger"]]
    by_id: dict[str, list[dict]] = {}
    unmentioned: list[dict] = []
    known = {c["id"] for c in doc["setpoint"]} | {a["id"] for a in doc["actions"]}
    for e in ledger:
        named = [m for m in mentions(e["text"]) if m in known]
        if not named:
            unmentioned.append(e)
        for m in named:
            by_id.setdefault(m, []).append(e)
    blocks = []
    for c in doc["setpoint"]:
        mark = "✅" if c["met"] else "·"
        blocks.append(Block(c["id"], f"{c['id']} {mark} {c['text']}", _order(by_id.get(c["id"], []))))
    for a in doc["actions"]:
        glyph = GLYPHS[a["result"]]
        blocks.append(Block(a["id"], f"{a['id']} {a['state']} {glyph} {a['title']}", _order(by_id.get(a["id"], []))))
    blocks.append(Block("unmentioned", "entries naming no clause or action", _order(unmentioned)))
    rules = [{**e, "markers": e["markers"] + ([f"amended by {' '.join(r['superseded_by'])}"] if r["superseded_by"] else [])}
             for r in doc.get("rules") or [] for e in ledger if e["id"] == r["id"]]
    if rules:
        blocks.append(Block("rules", "rules", rules))
    asks = _asks_lines(doc, today or date.today())
    if asks:
        blocks.append(Block("asks", "asks", lines=asks))
    return blocks


def checkpoint_view(blocks: list[Block], color: bool = False) -> str:
    def paint(text: str, code: str | None) -> str:
        return f"{code}{text}{RESET}" if color and code else text

    lines: list[str] = []
    for b in blocks:
        if lines:
            lines.append("")
        lines.append(paint(b.head, BOLD))
        if b.lines:
            lines.extend(b.lines)
            continue
        if not b.entries:
            lines.append(paint("  (no entry)", DIM))
        for e in b.entries:
            stamp = format_stamp(Stamp(e["date"], None, e["time"], e["session"], e.get("name")))
            marks = "".join(f" ⟂ {m}" for m in e["markers"])
            lines.append(f"  {paint(e['id'], BOLD)} {paint(stamp, DIM)}{marks} {e['text']}")
    return "\n".join(lines)
