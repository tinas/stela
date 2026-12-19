"""`stela diff`: how guidance changed between a git ref and the working tree, for reviewers."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .core import StelaError
from .render import SKILL_DIRS, TARGET_DIRS
from .resolve import lock_entries

MAX_DIFF_LINES = 400


def _git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if check and r.returncode:
        raise StelaError(f"git {' '.join(args)}: {r.stderr.strip() or 'failed'}")
    return r


def _at(root: Path, ref: str, rel: str) -> str | None:
    prefix = _git(root, "rev-parse", "--show-prefix").stdout.strip()
    r = _git(root, "show", f"{ref}:{prefix}{rel}", check=False)
    return r.stdout if r.returncode == 0 else None


def lock_delta(old: str | None, new: str | None) -> list[tuple[str, str]]:
    """(stela id, what changed) between two stela.lock texts."""
    before, after = lock_entries(old or "") or {}, lock_entries(new or "") or {}
    out = []
    named = lambda e: e.get("version") or (e.get("commit") or "")[:12] or "(workspace)"
    for sid, e in after.items():
        b = before.get(sid)
        if b is None:
            out.append((sid, f"added ({e.get('source')}, {named(e)})"))
        elif b.get("version") != e.get("version"):
            out.append((sid, f"{b.get('version') or '–'} → {e.get('version') or '–'}"))
        elif b.get("commit") != e.get("commit"):
            out.append((sid, f"commit {str(b.get('commit'))[:12]} → {str(e.get('commit'))[:12]}"
                             + (f" (rev {b.get('rev')} → {e.get('rev')})" if b.get("rev") != e.get("rev") else "")))
        elif b.get("digest") != e.get("digest"):
            out.append((sid, "content changed" + (" under the same version" if e.get("version") else "")))
        elif b.get("inscriptions") != e.get("inscriptions"):
            out.append((sid, "inscriptions changed"))
    out += [(sid, f"removed ({b.get('source')}, {named(b)})") for sid, b in before.items() if sid not in after]
    return out


def generated_paths(root: Path) -> list[str]:
    """The generated agent files worth showing: AGENTS.md, one rule folder, and the skills."""
    paths = ["AGENTS.md"]
    rules = next((d for d in TARGET_DIRS.values() if (root / d).is_dir()), None)
    if rules:
        paths.append(rules)
    paths += [d for d in SKILL_DIRS.values() if (root / d).is_dir()][:1]
    return paths


def guidance_diff(root: Path, ref: str, markdown: bool = False) -> str:
    """A report of what changed in stela.lock and in the generated agent files since `ref`."""
    lock = root / "stela.lock"
    delta = lock_delta(_at(root, ref, "stela.lock"), lock.read_text(encoding="utf-8") if lock.is_file() else None)
    paths = generated_paths(root)
    stat = _git(root, "diff", "--stat", ref, "--", *paths, check=False).stdout.rstrip()
    patch = _git(root, "diff", ref, "--", *paths, check=False).stdout.splitlines()
    if not delta and not patch:
        return "" if markdown else f"no guidance changed since {ref}\n"
    clipped = len(patch) > MAX_DIFF_LINES
    patch = patch[:MAX_DIFF_LINES] + ([f"… {len(patch) - MAX_DIFF_LINES} more lines"] if clipped else [])
    if not markdown:
        out = [f"guidance changes since {ref}:"] + [f"  {sid}: {change}" for sid, change in delta]
        return "\n".join(out + ([stat] if stat else [])) + "\n"
    out = ["<!-- stela-diff -->", "### Stela: guidance changes", "",
           "What coding agents read in this repository changes with this pull request.", ""]
    if delta:
        out += ["| Stela | Change |", "|---|---|"] + [f"| `{sid}` | {change} |" for sid, change in delta] + [""]
    if patch:
        out += ["<details><summary>Generated agent files</summary>", "", "```diff", *patch, "```", "", "</details>", ""]
    return "\n".join(out)
