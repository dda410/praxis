"""praxis — read ROADMAP.org, run checks, report. Writes the file only through append, set and link (write.py).

Usage:
    praxis status [--json] [--no-checks] [--no-recontact] [--color auto|always|never] [--path FILE]
    praxis check <action id> [--path FILE]
    praxis ledger [L<n>] [--last N] [--for a<n>] [--signer | --machine] [--color auto|always|never] [--path FILE]
    praxis context <id>... [--no-checks] [--width N] [--color auto|always|never] [--path FILE]
    praxis stamp [--entry] [--path FILE]
    praxis append [<text>] [--path FILE]
    praxis set <a<n>> <STATE> [--evidence TEXT] [--done] [--entry TEXT] [--path FILE]
    praxis link <a<n>> <C<n>> [--path FILE]
    praxis capture <a<n>> --slug NAME [--path FILE] -- <command>
    praxis checkpoint [--no-checks] [--color auto|always|never] [--path FILE]

Every subcommand also takes --roadmap SLUG for the roadmap at roadmaps/SLUG/ROADMAP.org; the full
usage is in docs/praxis-spec.md, section 3.

Exit codes: 0 ok, 1 any violation (or a failed single check), 2 parse error / missing file.
"""
from __future__ import annotations
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from .checkpoint import build_checkpoint, checkpoint_view
from .checks import run_all, run_check, run_check_at
from .context import ID_RE, build_context, context_view
from .invariants import violations
from .links import all_links, ledger_links
from .model import STATES, ParseError
from .parse import parse_roadmap
from .recontact import run_recontact
from .render import diff_rows, diff_view, ledger_view, select_ledger, table_view, to_dict
from .worktree import changed_since, stamp_datetime
from .write import (WriteError, append_lines, apply, block_text, expect_append, expect_link, expect_set,
                    ledger_line, link_action, next_ledger_id, read_text, set_action)


_ROADMAP_SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_CLOSED_RE = re.compile(r"^#\+CLOSED:[ \t]*\S", re.MULTILINE)   # a value on the same line: an empty line leaves it open


def project_root(path: Path) -> Path:
    """Where everything about a roadmap runs from (docs/praxis-spec.md, section 1): the folder that
    holds `roadmaps/` for a file at `<dir>/roadmaps/<slug>/ROADMAP.org`, the file's own folder for any other."""
    home = path.parent
    if path.name == "ROADMAP.org" and home.parent.name == "roadmaps":
        return home.parent.parent
    return home


def _is_open(path: Path) -> bool:
    """No `#+CLOSED:` with a value in the header. An unreadable file counts as open: the parse will say why."""
    try:
        head = path.read_text(encoding="utf-8", errors="replace")[:4096]
    except OSError:
        return True
    return not _CLOSED_RE.search(head.split("\n* ", 1)[0])


def find_roadmap(start: Path, explicit: str | None, slug: str | None = None) -> tuple[Path, Path]:
    """The roadmap a command works on, and its project root. In order: `--path`; `--roadmap <slug>`;
    an open `./ROADMAP.org`; the only open `roadmaps/*/ROADMAP.org`; a closed `./ROADMAP.org` when no
    roadmap in a folder is open; otherwise an error that names the open slugs, or says there is none."""
    if explicit and slug is not None:
        raise OSError("--path and --roadmap exclude each other")
    if explicit:
        p = Path(explicit).expanduser().resolve()
    elif slug is not None:
        if not _ROADMAP_SLUG_RE.match(slug) or slug in (".", ".."):
            raise OSError(f"--roadmap must be made of letters, digits, '.', '_' or '-', got {slug!r}")
        p = (start / "roadmaps" / slug / "ROADMAP.org").resolve()
    else:
        root_file = (start / "ROADMAP.org").resolve()
        in_folders = sorted(q for q in (start / "roadmaps").glob("*/ROADMAP.org")
                            if q.is_file() and _ROADMAP_SLUG_RE.match(q.parent.name) and _is_open(q))
        if root_file.is_file() and _is_open(root_file):
            return root_file, root_file.parent   # the roadmap of this very folder, wherever the folder lives
        elif len(in_folders) == 1:
            p = in_folders[0].resolve()
        elif len(in_folders) > 1:
            names = " ".join(q.parent.name for q in in_folders)
            raise FileNotFoundError(f"several roadmaps open: {names}; name one with --roadmap")
        elif root_file.is_file():
            return root_file, root_file.parent
        else:
            raise FileNotFoundError("no ROADMAP.org here")
    if not p.is_file():
        raise FileNotFoundError(f"no ROADMAP.org at {p}")
    return p, project_root(p)


def _home(rm, root: Path) -> Path:
    """The roadmap's own folder, where its `traces/` sit: the project root, or `roadmaps/<slug>/` under it."""
    return root / Path(rm.path).parent


def _relative(path: Path, root: Path) -> str:
    """The roadmap's path as the documents and the messages carry it: from its project root."""
    return path.relative_to(root).as_posix()


def current_branch(root: Path) -> str | None:
    try:
        proc = subprocess.run(["git", "symbolic-ref", "--short", "HEAD"], cwd=str(root),
                              capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout.strip() or None if proc.returncode == 0 else None


def use_color(mode: str, stream) -> bool:
    """auto: color only on a terminal, unless NO_COLOR is set or TERM is dumb."""
    if mode == "always":
        return True
    if mode == "never":
        return False
    if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
        return False
    isatty = getattr(stream, "isatty", None)
    return bool(isatty and isatty())


def _load(args) -> tuple:
    path, root = find_roadmap(Path.cwd(), args.path, getattr(args, "roadmap", None))
    text = path.read_text(encoding="utf-8")
    rm = parse_roadmap(text, path=_relative(path, root))
    return rm, root


def cmd_status(args) -> int:
    rm, root = _load(args)
    doc = _status_doc(args, rm, root)
    if args.json:
        if args.no_ledger:
            doc["ledger"] = None   # the flags were computed on the whole ledger before this
        print(json.dumps(doc, ensure_ascii=False, indent=2))
    else:
        print(table_view(doc, color=use_color(args.color, sys.stdout)))
    return 1 if doc["summary"]["violations"] else 0


def cmd_diff(args) -> int:
    """The actions whose state and check result disagree: what orient would correct."""
    rm, root = _load(args)
    args.no_checks = False
    doc = _status_doc(args, rm, root)
    rows = diff_rows(doc)
    if args.json:
        print(json.dumps([{k: r[k] for k in ("id", "state", "result", "expected")} for r in rows], ensure_ascii=False, indent=2))
    else:
        rc = doc["recontact"]
        if rc is not None and rc["exit"] != 0:
            for line in rc["lines"] or [f"exit {rc['exit']}"]:
                print(f"recontact: {line}")
        print(diff_view(rows, color=use_color(args.color, sys.stdout)))
    return 1 if rows else 0


def cmd_arms(args) -> int:
    """Network commands of the checks that the #+RECONTACT script does not cover; unknown commands listed apart."""
    from .arms import report
    rm, root = _load(args)
    uncovered, unknown = report(rm, root)
    if uncovered:
        print("uncovered network:")
        print("\n".join(f"  {aid}: {cmd}" for aid, cmd in uncovered))
    else:
        print("no uncovered network command")
    if unknown:
        print("unknown:")
        print("\n".join(f"  {aid}: {cmd}" for aid, cmd in unknown))
    return 1 if uncovered else 0


def cmd_check(args) -> int:
    rm, root = _load(args)
    try:
        action = rm.action(args.id)
    except KeyError:
        print(f"error: no action {args.id} in {rm.path}", file=sys.stderr)
        return 2
    if args.at:
        try:
            res = run_check_at(action.check, root, args.at, rm.header.check_timeout, home=_home(rm, root))
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        sha = subprocess.run(["git", "rev-parse", "--short", args.at], cwd=str(root), capture_output=True, text=True).stdout.strip()
        label = f"{action.id} at {sha}"
    else:
        res = run_check(action.check, root, rm.header.check_timeout)
        label = action.id
    print(f"{label}: {res.result}" + (f" (exit {res.returncode})" if res.returncode is not None else ""))
    if res.stdout:
        print(res.stdout.rstrip())
    if res.stderr:
        print(res.stderr.rstrip(), file=sys.stderr)
    return 0 if res.result == "passed" else 1


WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def make_stamp(now: datetime, session: str | None, seconds: bool = False, name: str | None = None) -> str:
    """`[YYYY-MM-DD Www HH:MM xxxxxxxx]`, weekday in English whatever the locale (docs/praxis-spec.md, section 3:
    the stamp comes from the clock at the moment of the write, never from the model's memory). `seconds=True`
    writes `HH:MM:SS`; the default stays at the minute, and without a name, for callers that import it (logos).
    `name` closes the stamp with who wrote: only a roadmap in format 5 may carry it."""
    parts = [now.strftime("%Y-%m-%d"), WEEKDAYS[now.weekday()], now.strftime("%H:%M:%S" if seconds else "%H:%M")]
    if session:
        parts.append(session[:8])
    if name:
        parts.append(name)
    return "[" + " ".join(parts) + "]"


def signer_name(root: Path) -> str | None:
    """Who is writing, as git knows them: `git config user.name` read in `root`, whitespace folded,
    brackets dropped. None when git has no name here, or when what is left does not begin with a
    letter (the parser would not read it as a name)."""
    try:
        proc = subprocess.run(["git", "config", "user.name"], cwd=str(root), capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    name = " ".join(proc.stdout.replace("[", " ").replace("]", " ").split()) if proc.returncode == 0 else ""
    return name if name[:1].isalpha() else None


def _stamp_now(rm, root: Path) -> str:
    """The stamp of this instant for a write to `rm`: with the writer's name in format 5, without below."""
    name = signer_name(root) if rm.header.format >= 5 else None
    return make_stamp(datetime.now(), _session(), seconds=True, name=name)


def _session() -> str | None:
    return os.environ.get("CLAUDE_CODE_SESSION_ID") or None


def cmd_stamp(args) -> int:
    session = _session()
    if args.entry:
        rm, root = _load(args)
        print(f"{next_ledger_id(rm)} {_stamp_now(rm, root)}")
    else:
        print(make_stamp(datetime.now(), session, seconds=True))   # reads no file, and so never a name
    if not session:
        print("no session", file=sys.stderr)
    return 0


def _write_target(args) -> tuple:
    """The roadmap to write: its path, root, text as on disk, and the parse of that text."""
    path, root = find_roadmap(Path.cwd(), args.path, getattr(args, "roadmap", None))
    original = read_text(path)
    return path, root, original, parse_roadmap(original, path=_relative(path, root))


def _after_write(path: Path, root: Path, new: str) -> None:
    """The violations that can be read without running checks, after a write. Never blocks."""
    rm = parse_roadmap(new, path=_relative(path, root))
    viol = violations(rm, None, all_links(rm, root, check_commits=False))
    for aid, codes in viol.items():
        for code in codes:
            print(f"violation: {aid}: {code}")


def cmd_append(args) -> int:
    """Append one ledger entry: the next L<n>, the stamp of this instant, the caller's text."""
    path, root, original, rm = _write_target(args)
    text = args.text if args.text is not None else sys.stdin.read()
    try:
        line = ledger_line(next_ledger_id(rm), _stamp_now(rm, root), text)
        new = apply(path, original, lambda lines: append_lines(lines, line), expect_append(line))
    except WriteError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(line)
    _after_write(path, root, new)
    return 0


def cmd_set(args) -> int:
    """An action's state, and optionally its evidence, its done stamp and a ledger entry, all with
    one stamp. Runs no check (docs/praxis-spec.md, section 3, set)."""
    path, root, original, rm = _write_target(args)
    stamp = _stamp_now(rm, root)
    try:
        entry = ledger_line(next_ledger_id(rm), stamp, args.entry) if args.entry is not None else None

        def edit(lines: list[str]) -> list[str]:
            out = set_action(lines, rm, args.id, args.state, args.evidence, stamp if args.done else None)
            return append_lines(out, entry) if entry else out
        new = apply(path, original, edit, expect_set(args.id, args.state, args.evidence, stamp if args.done else None, entry))
    except WriteError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(block_text(new, args.id))
    if entry:
        print(entry)
    _after_write(path, root, new)
    return 0


def cmd_link(args) -> int:
    """Add an action to a clause's `Met by:`. The reason goes in the ledger with `append`."""
    path, root, original, rm = _write_target(args)
    try:
        if link_action(original.splitlines(keepends=True), rm, args.id, args.clause) is None:
            print(f"{args.id} already meets {args.clause}: nothing written")
            return 0
        new = apply(path, original, lambda lines: link_action(lines, rm, args.id, args.clause),
                    expect_link(args.id, args.clause))
    except WriteError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    met_by = next(c.met_by for c in parse_roadmap(new, path=path.name).clauses if c.id == args.clause)
    print(f"{args.clause} Met by: {' '.join(met_by)}")
    _after_write(path, root, new)
    return 0


def cmd_capture(args) -> int:
    """Run a command and keep its output as traces/<a<n>>-<slug>-<day>.log; exits with the command's code."""
    from datetime import date
    from .capture import SLUG_RE, run_capture
    rm, root = _load(args)
    command = " ".join(args.command).strip()
    if all(a.id != args.id for a in rm.actions):
        print(f"error: no action {args.id} in {rm.path}", file=sys.stderr)
        return 2
    if not SLUG_RE.match(args.slug):
        print(f"error: --slug must be made of letters, digits, '.', '_' or '-', got {args.slug!r}", file=sys.stderr)
        return 2
    if not command:
        print("error: no command after --", file=sys.stderr)
        return 2
    path, code = run_capture(root, args.id, args.slug, command, date.today(), home=_home(rm, root))
    print(path.relative_to(root))
    return code


def cmd_ledger(args) -> int:
    rm, _root = _load(args)
    if args.id is not None and all(e.id != args.id for e in rm.ledger):
        print(f"error: no ledger entry {args.id} in {rm.path}", file=sys.stderr)
        return 2
    kind = "signer" if args.signer else "machine" if args.machine else None
    try:
        kept, hidden = select_ledger(rm.ledger, last=args.last, entry_id=args.id, for_action=args.for_action,
                                     kind=kind, grep=args.grep)
    except re.error as e:
        print(f"error: bad --grep pattern: {e}", file=sys.stderr)
        return 2
    print(ledger_view(kept, color=use_color(args.color, sys.stdout), hidden=hidden))
    return 0


def _status_doc(args, rm, root, only: set[str] | None = None, scope: str = "full") -> dict:
    """The status document. `scope="full"` (status, checkpoint) computes every reading the flags
    need: the hook, every action's links, the ledger's commit links, the work-since scan.
    `scope="view"` (context, graph) resolves only the links of the actions in `only` (all when
    None) and runs none of the flag readings: a view draws no flag, so it pays for none."""
    full = scope == "full"
    recontact = None
    if full and rm.header.recontact and not getattr(args, "no_checks", False) and not getattr(args, "no_recontact", False):
        recontact = run_recontact(rm.header.recontact, root, rm.header.check_timeout)
    results = None if args.no_checks else run_all(rm, root, rm.header.check_timeout, only)
    links = all_links(rm, root, only=None if full else only)
    entry_links = ledger_links(rm, root) if full else None
    work = changed_since(root, stamp_datetime(rm.ledger[-1].stamp), exclude=root / rm.path) if full and rm.ledger else None
    return to_dict(rm, results, violations(rm, results, links), current_branch(root), links,
                   recontact=recontact, ledger_links=entry_links, work=work)


def cmd_context(args) -> int:
    """The union of the given ids' neighbourhoods, one hop out, as layered text (clauses / actions /
    ledger / grounds). Checks run only for the actions the view shows."""
    rm, root = _load(args)
    known = {c.id for c in rm.clauses} | {a.id for a in rm.actions} | {e.id for e in rm.ledger}
    for fid in args.ids:
        if fid not in known:
            print(f"error: no {fid} in {rm.path}", file=sys.stderr)
            return 2
    color = use_color(args.color, sys.stdout)
    width = args.width or (shutil.get_terminal_size().columns if sys.stdout.isatty() else 100)
    doc = _status_doc(argparse.Namespace(no_checks=True), rm, root, only=set(), scope="view")
    shown = {l.id for l in build_context(doc, args.ids, root).actions if l.status != "missing"}
    doc = _status_doc(args, rm, root, only=shown, scope="view")
    print(context_view(build_context(doc, args.ids, root, signer=args.signer), color=color, width=width, brief=args.brief))
    return 0


def cmd_checkpoint(args) -> int:
    """Ledger entries grouped by the clause or action they mention, latest first (docs/praxis-spec.md, section 3)."""
    rm, root = _load(args)
    doc = _status_doc(args, rm, root)
    print(checkpoint_view(build_checkpoint(doc), color=use_color(args.color, sys.stdout)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="praxis", description="read ROADMAP.org, run checks, report")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status", help="parse, run every check, print table or JSON")
    s.add_argument("--json", action="store_true")
    s.add_argument("--no-checks", action="store_true", help="skip running checks (result: null)")
    s.add_argument("--no-recontact", action="store_true", help="skip the #+RECONTACT: hook; checks still run")
    s.add_argument("--color", choices=["auto", "always", "never"], default="auto",
                   help="color the table view (auto: only on a terminal, honors NO_COLOR)")
    s.add_argument("--no-ledger", action="store_true", help="with --json: \"ledger\": null (flags still read the whole ledger)")
    s.add_argument("--path", help="explicit ROADMAP.org path (root = its directory)")
    s.set_defaults(func=cmd_status)
    df = sub.add_parser("diff", help="actions whose state and check result disagree; exit 1 if any")
    df.add_argument("--json", action="store_true")
    df.add_argument("--no-recontact", action="store_true", help="skip the #+RECONTACT: hook; checks still run")
    df.add_argument("--color", choices=["auto", "always", "never"], default="auto")
    df.add_argument("--path")
    df.set_defaults(func=cmd_diff)
    ar = sub.add_parser("arms", help="network commands of the checks that #+RECONTACT does not cover; exit 1 if any")
    ar.add_argument("--path")
    ar.set_defaults(func=cmd_arms)
    c = sub.add_parser("check", help="run one action's check and show its output")
    c.add_argument("id")
    c.add_argument("--at", metavar="COMMIT", help="run the check in a temporary worktree of that commit")
    c.add_argument("--path")
    c.set_defaults(func=cmd_check)
    ld = sub.add_parser("ledger", help="print the ledger as written; runs no checks")
    ld.add_argument("id", nargs="?", help="one entry, L<n>")
    ld.add_argument("--last", type=int, metavar="N", help="only the last N entries")
    ld.add_argument("--for", dest="for_action", metavar="a<n>", help="only entries that name this action")
    ld.add_argument("--grep", metavar="REGEX", help="only entries whose text matches, case-insensitive")
    who = ld.add_mutually_exclusive_group()
    who.add_argument("--signer", action="store_true", help="only entries the signer triggered (decide, prior, started, chain authorized, closed)")
    who.add_argument("--machine", action="store_true", help="only entries orient, gates and chains wrote (recontact, reverted, gate result, started under, chain stopped, correction)")
    ld.add_argument("--color", choices=["auto", "always", "never"], default="auto")
    ld.add_argument("--path")
    ld.set_defaults(func=cmd_ledger)
    cx = sub.add_parser("context", help="the neighbourhood of one or more ids as layered text: clauses, actions, ledger, grounds")
    cx.add_argument("ids", nargs="+", metavar="id", help="a<n>, C<n> or L<n>; several ids merge into one view")
    cx.add_argument("--no-checks", action="store_true", help="skip running the shown actions' checks (glyph: ·)")
    cx.add_argument("--brief", action="store_true", help="each ledger entry on one line, cut to the width")
    cx.add_argument("--signer", action="store_true",
                    help="the signer's entries, the last machine entry per action shown, and the corrections of the entries kept")
    cx.add_argument("--width", type=int, metavar="N", help="wrap at N columns (default: the terminal's, else 100)")
    cx.add_argument("--color", choices=["auto", "always", "never"], default="auto")
    cx.add_argument("--path")
    cx.set_defaults(func=cmd_context)
    st = sub.add_parser("stamp", help="print the stamp of this instant from the clock and $CLAUDE_CODE_SESSION_ID")
    st.add_argument("--entry", action="store_true", help="read the roadmap and print the next L<n> before the stamp")
    st.add_argument("--path")
    st.set_defaults(func=cmd_stamp)
    ap = sub.add_parser("append", help="append one ledger entry: next L<n>, stamp, the text (argument or stdin)")
    ap.add_argument("text", nargs="?", help="the entry text; read from stdin when absent")
    ap.add_argument("--path")
    ap.set_defaults(func=cmd_append)
    se = sub.add_parser("set", help="set an action's state; optionally its evidence, done stamp and a ledger entry, one stamp")
    se.add_argument("id")
    se.add_argument("state", choices=list(STATES))
    se.add_argument("--evidence", metavar="TEXT", help="write the evidence field (replaces it)")
    se.add_argument("--done", action="store_true", help="write the done field with this instant's stamp")
    se.add_argument("--entry", metavar="TEXT", help="also append a ledger entry, with the same stamp")
    se.add_argument("--path")
    se.set_defaults(func=cmd_set)
    lk = sub.add_parser("link", help="add an action to a clause's Met by:")
    lk.add_argument("id", metavar="a<n>")
    lk.add_argument("clause", metavar="C<n>")
    lk.add_argument("--path")
    lk.set_defaults(func=cmd_link)
    cap = sub.add_parser("capture", help="run a command and keep its output in traces/<a<n>>-<slug>-<day>.log")
    cap.add_argument("id", metavar="a<n>")
    cap.add_argument("--slug", required=True, help="the name part of the trace file: letters, digits, . _ -")
    cap.add_argument("--path")
    cap.add_argument("command", nargs="*", help="after --: the command, run with sh -c")
    cap.set_defaults(func=cmd_capture)
    cp = sub.add_parser("checkpoint", help="ledger entries grouped under the clause or action they name, latest first; printed, never written")
    cp.add_argument("--no-checks", action="store_true", help="skip running checks (glyph: ·)")
    cp.add_argument("--color", choices=["auto", "always", "never"], default="auto")
    cp.add_argument("--path")
    cp.set_defaults(func=cmd_checkpoint)
    for command in sub.choices.values():   # every subcommand that names a roadmap by --path names it by slug too
        command.add_argument("--roadmap", metavar="SLUG",
                             help="the roadmap at roadmaps/SLUG/ROADMAP.org; without it: ./ROADMAP.org, else the only open one")
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    tail: list[str] | None = None
    if argv[:1] == ["capture"] and "--" in argv:
        # the command after `--` is split off before argparse: older argparse (3.9, 3.11) leaves a
        # `*` positional empty when an option sits between the id and `--`
        cut = argv.index("--")
        argv, tail = argv[:cut], argv[cut + 1:]
    args = build_parser().parse_args(argv)
    if tail is not None:
        args.command = tail
    try:
        return args.func(args)
    except (OSError, UnicodeDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except ParseError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
