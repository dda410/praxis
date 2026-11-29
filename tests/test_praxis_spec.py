"""docs/praxis-spec.md, section 3, says what the CLI does: every subcommand and option of the parser
is in it, and every command its usage block names exists (the one-to-one the delivery asks for)."""
from __future__ import annotations
import argparse
import re
from pathlib import Path
from praxis import cli

REPO = Path(__file__).resolve().parent.parent
SPEC = (REPO / "docs" / "praxis-spec.md").read_text(encoding="utf-8")
SECTION_3 = SPEC.split("## 3. The CLI", 1)[1].split("### JSON document", 1)[0]
USAGE = SECTION_3.split("```", 2)[1]


def _subparsers() -> dict[str, argparse.ArgumentParser]:
    action = next(a for a in cli.build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    return dict(action.choices)


def test_every_parser_command_is_in_the_usage_block():
    for name in _subparsers():
        assert re.search(rf"^praxis {name}\b", USAGE, re.MULTILINE), name


def test_every_parser_option_is_in_section_3():
    for name, sub in _subparsers().items():
        for opt in sub._option_string_actions:
            if opt.startswith("--") and opt != "--help":
                assert f"`{opt}" in SECTION_3 or f"[{opt}" in USAGE or f" {opt}" in USAGE, f"{name} {opt}"


def test_every_usage_command_exists():
    names = set(_subparsers())
    for m in re.finditer(r"^praxis (\w+)", USAGE, re.MULTILINE):
        assert m.group(1) in names, m.group(1)
