"""praxis arms: which commands of the checks leave the machine, and whether #+RECONTACT covers them."""
from __future__ import annotations
from pathlib import Path
import pytest
from praxis import cli
from tests.praxis_helpers import ROADMAP, make_repo


def _kinds(check: str, root: Path = Path(".")) -> list[tuple[str, str]]:
    from praxis.arms import classify, commands, functions_of, key_of
    fns = functions_of(check)
    out = []
    for argv in commands(check):
        k = classify(argv, fns)
        if k != "local":
            out.append((k, " ".join(key_of(argv))))
    return out


@pytest.mark.parametrize("check,expected", [
    ("git show HEAD:f | grep -q x", []),
    ("! grep -q x f && { grep -q y f || exit 3; }", []),
    ('n(){ echo $1; } && [ "$(n a)" = a ]', []),
    ("uv run pytest -q && .venv/bin/python -m x && make t", []),
    ("f=$(ls traces/a-*.log | tail -1) && test -s \"$f\"", []),
    ("git rev-list HEAD -- f | while read c; do git show $c:f | sha256sum; done | grep -q ab", []),
    ("for x in a b; do test -n $x; done", []),
    ("git -C /some/repo ls-files x", []),
    ("git fetch -q origin && git log", [("network", "git fetch")]),
    ("aws glue get-table --name t", [("network", "aws glue")]),
    ("X=1 curl -s https://e/x | jq .", [("network", "curl")]),
    ("ddd status", [("unknown", "ddd")]),
    ("timeout 20 curl -s https://e/x", [("network", "curl")]),
    ("timeout -k 5 20 git fetch -q origin", [("network", "git fetch")]),
    ("echo u | xargs -n1 curl -s", [("network", "curl")]),
    ("env X=1 aws glue get-table", [("network", "aws glue")]),
    ("command curl x", [("network", "curl")]),
    ("nohup ssh h true", [("network", "ssh")]),
    ("uv run aws sts get-caller-identity", [("network", "aws sts")]),
    ("timeout 5 grep -q x f", []),
    ("s=${b#*\\* One session, six steps} && t=${s%%\\* Why an orthopraxy*} && echo \"$t\" | grep -q x", []),
])
def test_classify(check, expected):
    assert _kinds(check) == expected


def test_covers_prefix():
    from praxis.arms import covered, covers
    assert covered(["aws", "glue", "get-table"], covers("#!/bin/sh\n# covers: aws\n"))
    assert covered(["aws", "glue"], covers("# covers: aws glue\n"))
    assert not covered(["gh", "api"], covers("# covers: aws glue\n"))


def test_cmd_arms_exit(tmp_path: Path, capsys, monkeypatch):
    text = ROADMAP.replace("- check :: false", "- check :: curl -s https://example.org | grep -q x")
    make_repo(tmp_path, text)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["arms"]) == 1
    assert "a7: curl" in capsys.readouterr().out
    covered_text = text.replace("#+PRAXIS: 2", "#+PRAXIS: 3\n#+RECONTACT: traces/recontact.sh")
    (tmp_path / "ROADMAP.org").write_text(covered_text)
    (tmp_path / "traces" / "recontact.sh").write_text("#!/bin/sh\n# covers: curl\nexit 0\n")
    assert cli.main(["arms"]) == 0
