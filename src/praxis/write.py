"""The only writes the CLI makes to ROADMAP.org (docs/praxis-spec.md, section 1 and section 3:
append, set, link). Each one changes only the lines the command names in the original text,
re-reads the result with the parser, checks that the file on disk is still the text it read,
and replaces the file atomically; otherwise it writes nothing. Everything else in the file
(comments, blank lines, long checks, continuation lines, line endings) stays byte for byte.
"""
from __future__ import annotations
import dataclasses
import os
import re
import shutil
from pathlib import Path
from typing import Callable
from .model import ParseError, Roadmap
from .parse import parse_roadmap, parse_stamp

_ENTRY_START_RE = re.compile(r"^- L\d+ \[")
_TEXT_ID_RE = re.compile(r"^L\d+ \[")


class WriteError(Exception):
    """Nothing was written; the message says why."""


def is_continuation(bare: str) -> bool:
    """A continuation line as the parser reads it: indented by any space or tab, not blank."""
    return bare[:1] in (" ", "\t") and bool(bare.strip())


def read_text(path: Path) -> str:
    """The file as it is on disk, line endings kept."""
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def eol_of(lines: list[str]) -> str:
    """The file's line ending: CRLF when most lines end so, else LF."""
    crlf = sum(1 for l in lines if l.endswith("\r\n"))
    return "\r\n" if crlf * 2 > len(lines) else "\n"


def apply(path: Path, original: str, edit: Callable[[list[str]], list[str]],
          expect: Callable[[Roadmap, Roadmap], bool] | None = None) -> str:
    """Run `edit` on the lines of `original` (line endings kept), refuse a result the parser
    rejects, a result whose model changed more than `expect` allows (old model, new model), or a
    file changed on disk since `original` was read; then replace the file atomically with its
    mode kept. Returns the new text."""
    path = Path(path)
    new = "".join(edit(original.splitlines(keepends=True)))
    try:
        new_rm = parse_roadmap(new, path=path.name)
    except ParseError as e:
        raise WriteError(f"the result would not parse, nothing written: {e}")
    if expect is not None and not expect(parse_roadmap(original, path=path.name), new_rm):
        raise WriteError("the result would change more than the command names, nothing written")
    if read_text(path) != original:
        raise WriteError(f"{path.name} changed on disk since it was read, nothing written")
    tmp = path.with_name(f".{path.name}.praxis-{os.getpid()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(new)
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    return new


def next_ledger_id(rm: Roadmap) -> str:
    return f"L{int(rm.ledger[-1].id[1:]) + 1}" if rm.ledger else "L1"


def ledger_line(lid: str, stamp: str, text: str) -> str:
    """`- L<n> [stamp] text` on one line: newlines in `text` become spaces. Refuses an empty text
    and a text that already starts with an id and a stamp."""
    flat = " ".join(text.split())
    if not flat:
        raise WriteError("empty entry text, nothing written")
    if _TEXT_ID_RE.match(flat):
        raise WriteError("the text starts with an id and a stamp; give the text alone, praxis adds both")
    return f"- {lid} {stamp} {flat}"


def _ledger_section(lines: list[str]) -> int:
    for i, l in enumerate(lines):
        if l.rstrip("\r\n").rstrip() == "* Ledger":
            return i
    raise WriteError("no '* Ledger' section")


def append_lines(lines: list[str], entry_line: str) -> list[str]:
    """Insert `entry_line` after the last ledger entry and its continuation lines, before any
    trailing blank or comment lines; the line before it gains a line ending if it had none."""
    eol = eol_of(lines)
    start = _ledger_section(lines)
    at = start + 1
    for i in range(start + 1, len(lines)):
        bare = lines[i].rstrip("\r\n")
        if _ENTRY_START_RE.match(bare) or is_continuation(bare):
            at = i + 1
    out = list(lines)
    if at > 0 and not out[at - 1].endswith(("\n", "\r")):
        out[at - 1] += eol
    out.insert(at, entry_line + eol)
    return out


_FIELD_LINE_RE = re.compile(r"^- (\w+) ::")
_HEADING_RE = re.compile(r"^(\*\*\s+)(\S+)(\s.*)$")
FIELD_ORDER = ("source", "evidence", "check", "done")


def _block(lines: list[str], heading: int) -> tuple[int, int]:
    """[heading, end) of an action block: up to the next heading, trailing blank lines left out."""
    end = heading + 1
    while end < len(lines) and not lines[end].startswith(("* ", "** ")):
        end += 1
    while end > heading + 1 and not lines[end - 1].strip():
        end -= 1
    return heading, end


def _fields(lines: list[str], start: int, end: int) -> dict[str, tuple[int, int]]:
    """Each field's [first, last] line inside the block, continuation lines included."""
    out: dict[str, tuple[int, int]] = {}
    key = None
    for i in range(start + 1, end):
        bare = lines[i].rstrip("\r\n")
        m = _FIELD_LINE_RE.match(bare)
        if m:
            key = m.group(1)
            out[key] = (i, i)
        elif key is not None and is_continuation(bare):
            out[key] = (out[key][0], i)
        else:
            key = None
    return out


def _put(lines: list[str], heading: int, key: str, value: str, eol: str) -> list[str]:
    """Set one field of the block at `heading`: replace it (continuations included) or insert it
    after the last field that precedes it in FIELD_ORDER, else right after the heading."""
    start, end = _block(lines, heading)
    fields = _fields(lines, start, end)
    new_line = f"- {key} :: {value}" + eol
    if key in fields:
        first, last = fields[key]
        return lines[:first] + [new_line] + lines[last + 1:]
    at = start + 1
    for k in FIELD_ORDER[:FIELD_ORDER.index(key)]:
        if k in fields:
            at = max(at, fields[k][1] + 1)
    out = list(lines)
    if not out[at - 1].endswith(("\n", "\r")):
        out[at - 1] += eol
    out.insert(at, new_line)
    return out


def set_action(lines: list[str], rm: Roadmap, aid: str, state: str, evidence: str | None,
               done_stamp: str | None) -> list[str]:
    """The state word of `aid`'s heading, and optionally its evidence and done fields. Never removes
    a field: a revert to STRT leaves `done` where it is. Raises WriteError for an unknown id."""
    try:
        action = rm.action(aid)
    except KeyError:
        raise WriteError(f"no action {aid} in {rm.path}, nothing written")
    eol = eol_of(lines)
    heading = action.line - 1
    raw = lines[heading]
    bare = raw.rstrip("\r\n")
    m = _HEADING_RE.match(bare)
    if not m:
        raise WriteError(f"line {action.line} is not the heading of {aid}, nothing written")
    out = list(lines)
    out[heading] = m.group(1) + state + m.group(3) + raw[len(bare):]
    if evidence is not None:
        out = _put(out, heading, "evidence", " ".join(evidence.split()), eol)
    if done_stamp is not None:
        out = _put(out, heading, "done", done_stamp, eol)
    return out


def block_text(text: str, aid: str) -> str:
    """The action block of `aid` in `text`, for printing after a write."""
    lines = text.splitlines(keepends=True)
    rm = parse_roadmap(text)
    start, end = _block(lines, rm.action(aid).line - 1)
    return "".join(lines[start:end]).rstrip("\r\n")


def link_action(lines: list[str], rm: Roadmap, aid: str, cid: str) -> list[str] | None:
    """Add `aid` at the end of clause `cid`'s `Met by:` list, or add ` Met by: <aid>` at the end of
    the clause's last line. None when the action is already listed. Writes no ledger entry."""
    try:
        rm.action(aid)
    except KeyError:
        raise WriteError(f"no action {aid} in {rm.path}, nothing written")
    clause = next((c for c in rm.clauses if c.id == cid), None)
    if clause is None:
        raise WriteError(f"no clause {cid} in {rm.path}, nothing written")
    if aid in clause.met_by:
        return None
    last = clause.line - 1
    while last + 1 < len(lines) and is_continuation(lines[last + 1].rstrip("\r\n")):
        last += 1
    raw = lines[last]
    bare = raw.rstrip("\r\n").rstrip()
    # the parser wants `Met by:` to end the clause, so a clause with actions ends with their ids,
    # on its last line even when the list wraps
    tail = f" {aid}" if clause.met_by else f" Met by: {aid}"
    out = list(lines)
    out[last] = bare + tail + raw[len(raw.rstrip("\r\n")):]
    return out


# ---- what each write may change: apply() refuses anything more ----

def _bare(x):
    return dataclasses.replace(x, line=0)


def _same(old: list, new: list) -> bool:
    return [_bare(x) for x in old] == [_bare(x) for x in new]


def _entry_ok(old: Roadmap, new: Roadmap, entry: str | None) -> bool:
    if entry is None:
        return _same(old.ledger, new.ledger)
    m = re.match(r"^- (L\d+) \[([^\]]*)\] (.*)$", entry)
    return (_same(old.ledger, new.ledger[:-1]) and len(new.ledger) == len(old.ledger) + 1
            and new.ledger[-1].id == m.group(1) and new.ledger[-1].text == m.group(3))


def expect_append(entry: str) -> Callable[[Roadmap, Roadmap], bool]:
    return lambda old, new: (_same(old.actions, new.actions) and _same(old.clauses, new.clauses)
                             and _entry_ok(old, new, entry))


def expect_set(aid: str, state: str, evidence: str | None, done_stamp: str | None,
               entry: str | None) -> Callable[[Roadmap, Roadmap], bool]:
    def ok(old: Roadmap, new: Roadmap) -> bool:
        if [a.id for a in old.actions] != [a.id for a in new.actions]:
            return False
        for a, b in zip(old.actions, new.actions):
            if a.id != aid:
                if _bare(a) != _bare(b):
                    return False
                continue
            want_ev = " ".join(evidence.split()) if evidence is not None else a.evidence
            want_done = parse_stamp(done_stamp[1:-1], 0, "", names=True) if done_stamp is not None else a.done
            if (b.state, b.title, b.source, b.check, b.evidence, b.done) != (state, a.title, a.source, a.check, want_ev, want_done):
                return False
        return _same(old.clauses, new.clauses) and _entry_ok(old, new, entry)
    return ok


def expect_link(aid: str, cid: str) -> Callable[[Roadmap, Roadmap], bool]:
    def ok(old: Roadmap, new: Roadmap) -> bool:
        if [c.id for c in old.clauses] != [c.id for c in new.clauses]:
            return False
        for a, b in zip(old.clauses, new.clauses):
            want = a.met_by + [aid] if a.id == cid else a.met_by
            if (b.text, b.met_by) != (a.text, want):
                return False
        return _same(old.actions, new.actions) and _same(old.ledger, new.ledger)
    return ok
