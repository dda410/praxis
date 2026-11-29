"""Which commands of the checks leave the machine, and whether the #+RECONTACT script covers them
(docs/praxis-spec.md, section 3, arms).

A check that reaches the network depends on paths that are not the work (a token, a VPN, a
remote); when one closes, the check fails and reads like a regression. #+RECONTACT verifies the
paths it declares with `# covers: <tool> [<sub>…]` lines; `arms` lists the network commands the
checks use that no such line covers. It reads the text of the checks only: a script or an
interpreter that goes on the network by itself is not seen.

Three classes: local (system tools, shell builtins, interpreters and build tools, scripts of the
repository, git subcommands that stay here, functions defined in the same check); network (a known
list, and git fetch/pull/push/clone/ls-remote/remote/submodule); unknown (everything else, listed
but never failing).
"""
from __future__ import annotations
import os
import re
import shlex
from pathlib import Path
from .model import Roadmap

LOCAL = frozenset("""
cat head tail wc sort uniq cut tr tee xargs sed awk grep egrep fgrep diff cmp comm find ls stat test [ [[ ]] ]
true false echo printf sha256sum sha1sum md5sum date basename dirname realpath readlink mkdir touch rm mv cp ln
jq yq tar gzip gunzip unzip zcat file seq expr bc read set export local return exit shift cd pwd sleep timeout
env command type printenv which sh bash zsh python python3 pytest uv pip pip3 make node npm npx ruby perl
praxis logos wait trap eval source . : unset
""".split())
NETWORK = frozenset("""
curl wget ssh scp sftp rsync nc ncat telnet ftp aws gcloud gsutil az gh glab kubectl helm terraform
""".split())
NETWORK_GIT = frozenset("fetch pull push clone ls-remote remote submodule".split())
NETWORK_DOCKER = frozenset("pull push login".split())
KEYWORDS = frozenset("if then else elif fi while until do done in function { } ! time".split())
SEPARATORS = frozenset("&& || | ; & ( ) ;; |& \n".split()) | {"\n"}
_FUNC_RE = re.compile(r"(?:^|[;&|{(\s])(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\)\s*\{")
_ASSIGN_RE = re.compile(r"^[A-Za-z_]\w*=")
_COVERS_RE = re.compile(r"^\s*#\s*covers:\s*(.+?)\s*$", re.MULTILINE)


def functions_of(check: str) -> set[str]:
    """Shell functions the check defines (`n(){ …; }`): calling them is local."""
    return set(_FUNC_RE.findall(check))


def _substitutions(text: str) -> tuple[str, list[str]]:
    """`text` with every `$(…)` replaced by a placeholder word, and the bodies, nested ones included;
    every `${…}` replaced by a placeholder too (its words are patterns, not commands)."""
    bodies: list[str] = []
    out, i = [], 0
    while i < len(text):
        if text.startswith("${", i):     # a parameter expansion: words inside are no commands
            depth, j = 1, i + 2
            while j < len(text) and depth:
                depth += {"{": 1, "}": -1}.get(text[j], 0)
                j += 1
            out.append("PARAM")
            i = j
        elif text.startswith("$(", i):
            depth, j = 1, i + 2
            while j < len(text) and depth:
                depth += {"(": 1, ")": -1}.get(text[j], 0)
                j += 1
            inner = text[i + 2:j - 1]
            rest, nested = _substitutions(inner)
            bodies += [rest] + nested
            out.append(" SUBST ")
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out), bodies


def _tokens(text: str) -> list[str]:
    lex = shlex.shlex(text, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        return list(lex)
    except ValueError:            # an unbalanced quote: fall back to a plain split
        return text.split()


def commands(check: str) -> list[list[str]]:
    """The argv of each simple command of the check, `$(…)` bodies included, in order."""
    main, bodies = _substitutions(check)
    out: list[list[str]] = []
    for text in [main] + bodies:
        segment: list[str] = []
        for tok in _tokens(text) + [";"]:
            if tok in SEPARATORS or (tok and set(tok) <= set("&|;()")):
                argv = _argv(segment)
                if argv:
                    out.append(unwrap(argv))
                segment = []
            else:
                segment.append(tok)
    return out


# wrappers that run another command: (options that take a value, positional words before the command)
_WRAPPERS = {
    "timeout": ({"-k", "-s", "--kill-after", "--signal"}, 1),
    "env": ({"-u", "--unset", "-C", "--chdir", "-S", "--split-string"}, 0),
    "xargs": ({"-n", "-I", "-i", "-L", "-l", "-P", "-d", "-E", "-e", "-s", "-a", "--max-args", "--replace",
               "--max-lines", "--max-procs", "--delimiter", "--arg-file"}, 0),
    "nice": ({"-n", "--adjustment"}, 0),
    "sudo": ({"-u", "-g", "-h", "-p", "-C"}, 0),
    "command": (set(), 0), "exec": (set(), 0), "nohup": (set(), 0), "time": (set(), 0),
}


def unwrap(argv: list[str]) -> list[str]:
    """The command a wrapper runs (`timeout 20 curl …` → `curl …`, `uv run aws …` → `aws …`), wrappers
    nested any depth; the argv itself when nothing is wrapped."""
    while argv:
        name = os.path.basename(argv[0])
        if name == "uv" and argv[1:2] == ["run"]:
            rest = argv[2:]
            while rest and rest[0].startswith("-"):
                rest = rest[2:] if rest[0] in ("--with", "--python", "-p", "--project", "--directory", "--group",
                                               "--extra", "--env-file") else rest[1:]
            takes, skip = set(), 0
        elif name in _WRAPPERS:
            takes, skip = _WRAPPERS[name]
            rest = argv[1:]
        else:
            return argv
        while rest and (rest[0].startswith("-") or (name == "env" and _ASSIGN_RE.match(rest[0]))):
            rest = rest[2:] if rest[0] in takes else rest[1:]
        rest = rest[skip:]
        if not rest:
            return argv
        argv = rest
    return argv


def _argv(segment: list[str]) -> list[str]:
    words = list(segment)
    while words and (words[0] in KEYWORDS or _ASSIGN_RE.match(words[0])):
        words.pop(0)
    if not words or words[0] in ("for", "case", "esac", "SUBST") or words[0].startswith(("<", ">")) or words[0][:1].isdigit():
        return []
    return words


def key_of(argv: list[str]) -> list[str]:
    """The words that name what a command does: the tool, and for git, docker and the clouds the
    sub-command (`git fetch`, `aws glue`)."""
    name = os.path.basename(argv[0])
    if name in ("git", "docker", "aws", "gcloud", "az", "gh", "glab", "kubectl"):
        rest = argv[1:]
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in ("-C", "-c", "--git-dir", "--work-tree") else rest[1:]
        return [name] + rest[:1]
    return [name]


def classify(argv: list[str], functions: set[str]) -> str:
    """`local`, `network` or `unknown`."""
    key = key_of(argv)
    name = key[0]
    if argv[0] in functions:
        return "local"
    if name == "git":
        return "network" if key[1:] and key[1] in NETWORK_GIT else "local"
    if name == "docker":
        return "network" if key[1:] and key[1] in NETWORK_DOCKER else "unknown"
    if name in NETWORK:
        return "network"
    if "/" in argv[0] or argv[0].startswith(".") or name in LOCAL:
        return "local"
    return "unknown"


def covers(script_text: str) -> list[list[str]]:
    """The `# covers: <tool> [<sub>…]` declarations of a recontact script."""
    return [m.split() for m in _COVERS_RE.findall(script_text)]


def covered(argv: list[str], declared: list[list[str]]) -> bool:
    """A command is covered when a declaration is a prefix of its argv (`# covers: aws` covers `aws glue …`)."""
    key, words = key_of(argv), [os.path.basename(argv[0])] + argv[1:]
    return any(key[:len(d)] == d or words[:len(d)] == d for d in declared)


def report(roadmap: Roadmap, root: Path) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """(uncovered network commands, unknown commands), each as (action id, command key), deduplicated
    per action, in file order."""
    declared: list[list[str]] = []
    if roadmap.header.recontact:
        script = Path(root) / roadmap.header.recontact.split()[0]
        if script.is_file():
            declared = covers(script.read_text(encoding="utf-8", errors="replace"))
    uncovered: list[tuple[str, str]] = []
    unknown: list[tuple[str, str]] = []
    for a in roadmap.actions:
        if not a.check.strip():
            continue
        fns = functions_of(a.check)
        for argv in commands(a.check):
            kind = classify(argv, fns)
            row = (a.id, " ".join(key_of(argv)))
            if kind == "network" and not covered(argv, declared) and row not in uncovered:
                uncovered.append(row)
            elif kind == "unknown" and row not in unknown:
                unknown.append(row)
    return uncovered, unknown
