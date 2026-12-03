"""Run check-column commands. Read-only on the world; never prints.
Exit 0 passed, exit 3 pending (the trace is being produced, docs/praxis-spec.md, section 1, Check results), anything else failed."""
from __future__ import annotations
import glob
import re
import subprocess
from pathlib import Path
from .model import PENDING_EXIT, CheckResult, Roadmap

_TRACES_RE = re.compile(r"(?<![\w/.-])((?:roadmaps/[\w.-]+/)?traces/[\w./*?\[\]-]+)")


def unclosable_paths(cmd: str, root: Path) -> list[str]:
    out = []
    for p in _TRACES_RE.findall(cmd):
        if any(ch in p for ch in "*?["):
            if not glob.glob(str(root / p)):
                out.append(p)
        elif not (root / p).exists():
            out.append(p)
    return out


def run_check(cmd: str, root: Path, timeout: int) -> CheckResult:
    cmd = cmd.strip()
    if not cmd:
        return CheckResult("absent")
    if unclosable_paths(cmd, root):
        return CheckResult("unclosable")
    try:
        proc = subprocess.run(cmd, shell=True, cwd=str(root), capture_output=True,
                              text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        return CheckResult("timeout", None, (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""),
                           (e.stderr or b"").decode() if isinstance(e.stderr, bytes) else (e.stderr or ""))
    result = "passed" if proc.returncode == 0 else "pending" if proc.returncode == PENDING_EXIT else "failed"
    return CheckResult(result, proc.returncode, proc.stdout, proc.stderr)


def run_all(roadmap: Roadmap, root: Path, timeout: int, only: set[str] | None = None) -> dict[str, CheckResult]:
    """Every action's check, or with `only` just those ids (the others get no result at all)."""
    return {a.id: run_check(a.check, root, timeout) for a in roadmap.actions if only is None or a.id in only}


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True, timeout=60)


def run_check_at(cmd: str, root: Path, commit: str, timeout: int, home: Path | None = None) -> CheckResult:
    """Run a check against a past commit (docs/praxis-spec.md, section 3, check --at): in a temporary
    detached worktree of that commit, with `traces/` and `ROADMAP.org` of the roadmap's `home`
    (`root` itself unless the roadmap lives in `roadmaps/<slug>/`) linked in at the same place when
    the commit does not carry them, removed afterwards whatever happens. Raises ValueError when `root`
    is not in a git work tree or `commit` names no commit. Untracked files other than those two are
    absent, and a package installed in editable mode still imports the current tree's code."""
    import shutil
    import tempfile
    if _git(root, "rev-parse", "--is-inside-work-tree").stdout.strip() != "true":
        raise ValueError(f"{root} is not inside a git work tree")
    sha = _git(root, "rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}").stdout.strip()
    if not sha:
        raise ValueError(f"no commit {commit} in {root}")
    prefix = _git(root, "rev-parse", "--show-prefix").stdout.strip()   # the roadmap's directory inside the repository
    tmp = Path(tempfile.mkdtemp(prefix="praxis-at-"))
    wt = tmp / "wt"
    try:
        added = _git(root, "worktree", "add", "--detach", str(wt), sha)
        if added.returncode != 0:
            raise ValueError(f"git worktree add failed: {added.stderr.strip()}")
        here = wt / prefix
        here.mkdir(parents=True, exist_ok=True)
        inside = Path(home).resolve().relative_to(Path(root).resolve()) if home is not None else Path(".")
        (here / inside).mkdir(parents=True, exist_ok=True)
        for name in ("traces", "ROADMAP.org"):
            if (Path(root) / inside / name).exists() and not (here / inside / name).exists():
                (here / inside / name).symlink_to(Path(root).resolve() / inside / name)
        return run_check(cmd, here, timeout)
    finally:
        _git(root, "worktree", "remove", "--force", str(wt))
        _git(root, "worktree", "prune")
        shutil.rmtree(tmp, ignore_errors=True)
