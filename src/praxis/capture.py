"""praxis capture: run a command from the project root and keep its output as a trace beside the
roadmap (docs/praxis-spec.md, section 3, capture). Writes in the roadmap's traces/, never in the roadmap."""
from __future__ import annotations
import re
import subprocess
from datetime import date
from pathlib import Path

SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def capture_path(root: Path, aid: str, slug: str, day: str) -> Path:
    """`traces/<aid>-<slug>-<day>.log`, or the first free `-2`, `-3`, … before `.log`: never overwrites."""
    base = Path(root) / "traces" / f"{aid}-{slug}-{day}"
    p, n = base.with_name(base.name + ".log"), 2
    while p.exists():
        p, n = base.with_name(f"{base.name}-{n}.log"), n + 1
    return p


def run_capture(root: Path, aid: str, slug: str, command: str, today: date, home: Path | None = None) -> tuple[Path, int]:
    """Run `command` with `sh -c` in `root`, stdout and stderr together in arrival order, no timeout
    (it is the caller's command); write the trace once, at the end: first line
    `# captured <day> for <aid>: <command>`, then the output, then `# exit <code>`."""
    day = today.isoformat()
    proc = subprocess.run(["sh", "-c", command], cwd=str(root), stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace")
    out = proc.stdout
    if out and not out.endswith("\n"):
        out += "\n"
    path = capture_path(home or root, aid, slug, day)   # the trace sits beside its roadmap; the command ran in the project root
    path.parent.mkdir(exist_ok=True)
    path.write_text(f"# captured {day} for {aid}: {command}\n{out}# exit {proc.returncode}\n", encoding="utf-8")
    return path, proc.returncode
