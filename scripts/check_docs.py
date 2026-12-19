#!/usr/bin/env python3
"""Check that the console examples in the documentation still print what they show.

A ```console block is checked when its commands start with `bin/stela`, or when a comment right before it says
where to run it:

    <!-- doctest: cwd=examples/campaign-service -->

There, `stela` runs this repository's bin/stela. `<!-- doctest: skip … -->` (with a reason) skips a block.
Each block runs in a fresh copy of the repository, so commands may change files. Lines starting with `$ ` are
commands; the lines after one, up to the next command, are its expected output (stdout and stderr).

Usage: python3 scripts/check_docs.py [--update] [files...]

--update writes the actual output into the documents instead of reporting differences.
"""

from __future__ import annotations

import difflib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DIRECTIVE = re.compile(r"^<!--\s*doctest:\s*(.*?)\s*-->$")
IGNORE = shutil.ignore_patterns(".git", ".stela", "__pycache__", "*.egg-info", "build", "dist")   # a fresh clone


def blocks(path: Path):
    """(line number, directive, [(command, expected output lines, (first, end) line index)]) per console block."""
    lines = path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        if lines[i].strip() != "```console":
            i += 1
            continue
        j = i - 1
        while j >= 0 and not lines[j].strip():
            j -= 1
        m = DIRECTIVE.match(lines[j].strip()) if j >= 0 else None
        start, steps, i = i + 1, [], i + 1
        while i < len(lines) and lines[i].strip() != "```":
            if lines[i].startswith("$ "):
                steps.append((lines[i][2:], [], [i + 1, i + 1]))
            elif steps:
                steps[-1][1].append(lines[i])
                steps[-1][2][1] = i + 1
            i += 1
        yield start, (m.group(1) if m else ""), steps
        i += 1


def run(steps, cwd: str) -> list[tuple[str, list[str], list[str]]]:
    """Run the steps in a copy of the repository; (command, expected, actual) for each."""
    out = []
    with tempfile.TemporaryDirectory(prefix="stela-docs-") as tmp:
        copy = Path(tmp) / "repo"
        shutil.copytree(REPO, copy, ignore=IGNORE, symlinks=True)
        env = {**os.environ, "PYTHONUNBUFFERED": "1", "COLUMNS": "200"}
        prelude = f'stela() {{ "{copy}/bin/stela" "$@"; }}\n'
        for command, expected, _ in steps:
            r = subprocess.run(["bash", "-c", prelude + command + " 2>&1"], cwd=copy / cwd, env=env,
                               capture_output=True, text=True, timeout=300)
            out.append((command, expected, r.stdout.splitlines()))
    return out


def norm(lines: list[str]) -> list[str]:
    lines = [line.rstrip() for line in lines]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def main(files: list[str], update: bool = False) -> int:
    checked = skipped = 0
    failures = []
    for name in files:
        path = Path(name)
        replacements = []
        for line, directive, steps in blocks(path):
            if not steps:
                continue
            if directive.startswith("skip"):
                skipped += 1
                continue
            cwd = (re.search(r"cwd=(\S+)", directive) or [None, "."])[1]
            if not directive and not all(cmd.startswith("bin/stela") for cmd, _, _ in steps):
                continue  # illustrative: not marked to run
            checked += 1
            for (command, expected, actual), (_, _, span) in zip(run(steps, cwd), steps):
                if norm(expected) != norm(actual) and update:
                    replacements.append((span, norm(actual)))
                elif norm(expected) != norm(actual):
                    diff = "\n".join(difflib.unified_diff(norm(expected), norm(actual), "documented", "actual",
                                                          lineterm=""))
                    failures.append(f"{name}:{line}: $ {command}\n{diff}")
        if replacements:
            lines = path.read_text(encoding="utf-8").splitlines()
            for (first, end), actual in sorted(replacements, reverse=True):
                lines[first:end] = actual
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            print(f"updated {len(replacements)} output(s) in {name}")
    for f in failures:
        print(f"FAIL {f}\n")
    print(f"{checked} console blocks checked, {len(failures)} differ, {skipped} skipped")
    return 1 if failures else 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--update"]
    defaults = ["README.md", "examples/README.md", *sorted(map(str, Path("docs").glob("*.md")))]
    sys.exit(main(args or defaults, update="--update" in sys.argv[1:]))
