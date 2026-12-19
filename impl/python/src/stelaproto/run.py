"""Running checks (SPEC §5.1, §10.1) and evals (SPEC §5.2, §10.5)."""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .core import Guide, StelaError, glob_match, links_outside, unknown_keys
from .facts import target_facts
from .render import eval_context
from .resolve import Workspace, allow_line, resolve


@dataclass
class CheckResult:
    ins: Guide
    files: list[str]
    status: str  # passed | failed | skipped
    detail: str = ""
    findings: list[str] = field(default_factory=list)


def _sarif_findings(text: str) -> tuple[list[str], int]:
    data = json.loads(text)
    findings, errors = [], 0
    for run in data.get("runs", []):
        rules = ((run.get("tool") or {}).get("driver") or {}).get("rules") or []
        by_id = {rule.get("id"): rule for rule in rules}

        def rule_level(r: dict) -> str | None:
            """SARIF §3.27.10: a result without a level takes its rule's defaultConfiguration.level."""
            ref = r.get("rule") or {}
            index = r.get("ruleIndex", ref.get("index"))
            rule = rules[index] if isinstance(index, int) and 0 <= index < len(rules) else by_id.get(r.get("ruleId", ref.get("id")))
            return ((rule or {}).get("defaultConfiguration") or {}).get("level")

        for r in run.get("results", []):
            level = r.get("level") or rule_level(r) or "warning"
            errors += level == "error"
            loc = (r.get("locations") or [{}])[0].get("physicalLocation", {})
            where = loc.get("artifactLocation", {}).get("uri", "?")
            line = loc.get("region", {}).get("startLine")
            msg = (r.get("message") or {}).get("text", "").strip().splitlines()[0:1]
            findings.append(f"{level}: {where}{':' + str(line) if line else ''} {msg[0] if msg else ''}".rstrip())
    return findings, errors


def changed_files(root: Path, ref: str = "HEAD") -> list[str]:
    """Files under `root` that differ from `ref` (from its merge base with HEAD), committed or not, plus new
    untracked files. Deleted files are left out. Absolute paths."""
    def git(*args: str) -> str:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
        if r.returncode:
            raise StelaError(f"git {' '.join(args)}: {r.stderr.strip() or 'failed'}")
        return r.stdout

    base = ref if ref == "HEAD" else git("merge-base", ref, "HEAD").strip()
    names = git("diff", "--name-only", "--relative", "--diff-filter=ACMR", base).splitlines()
    names += git("ls-files", "--others", "--exclude-standard").splitlines()
    return sorted({str(root / n) for n in names if n and (root / n).is_file()})


def find_tool(tool: str, workspace: Path, outside: bool) -> str | None:
    """Look a check's tool up in the absolute directories of PATH, never in the current directory (SPEC §10.1).
    With `outside`, for checks from any stela but the workspace's, skip directories inside the workspace too, such as
    node_modules/.bin, where an installed package could put a program of the same name."""
    names = [tool] + ([tool + ext for ext in os.environ.get("PATHEXT", ".EXE;.BAT;.CMD").lower().split(";")]
                      if os.name == "nt" else [])
    top = workspace.resolve()
    for d in os.environ.get("PATH", "").split(os.pathsep):
        if not d or not os.path.isabs(d) or (outside and Path(d).resolve().is_relative_to(top)):
            continue
        for name in names:
            exe = os.path.join(d, name)
            if os.path.isfile(exe) and os.access(exe, os.X_OK):
                if outside and Path(exe).resolve().is_relative_to(top):
                    continue  # a link from outside to a program inside the workspace
                return exe
    return None


def run_checks(ws: Workspace, files: list[str]) -> list[CheckResult]:
    groups: dict[str, tuple[Guide, list[str]]] = {}
    for f in files:
        facts = target_facts(ws.root, ws.deps, f, None)
        for d in resolve(ws, facts).by_status("active"):
            if d.ins.kind == "check":
                groups.setdefault(d.ins.ref, (d.ins, []))[1].append(facts.path)
    results = []
    for ins, targets in groups.values():
        template = ins.args
        theirs = ins.stela.source != "workspace"
        if theirs:  # only the workspace's stela.toml runs a command: another stela gives the configuration, and
            # the [[use]] entry that brought it gives the command (SPEC §10.1)
            if ins.tool not in ins.stela.allow:
                results.append(CheckResult(ins, targets, "skipped",
                                           f"`{ins.tool}` is not in the checks of its [[use]] entry. "
                                           + allow_line(ins.stela, ins.tool)))
                continue
            template = ins.stela.allow[ins.tool]
        exe = find_tool(ins.tool, ws.root, outside=theirs)
        if not exe:
            where = " outside the workspace" if theirs else ""
            results.append(CheckResult(ins, targets, "skipped", f"`{ins.tool}` is not installed{where}"))
            continue
        args: list[str] = []
        for a in template:
            if a == "{files}":
                args += targets
            else:
                args.append(a.replace("{path}", str(ins.abspath)))
        proc = subprocess.run([exe, *args], cwd=ws.root, capture_output=True, text=True, timeout=600)
        try:
            findings, errors = _sarif_findings(proc.stdout)
        except (json.JSONDecodeError, AttributeError):
            status = "failed" if proc.returncode else "passed"
            results.append(CheckResult(ins, targets, status, f"exit {proc.returncode}, no SARIF on stdout"))
            continue
        results.append(CheckResult(ins, targets, "failed" if errors else "passed",
                                   f"{len(findings)} finding(s)", findings))
    return results


# ------------------------------------------------------------------ evals

@dataclass
class EvalResult:
    ins: Guide
    passed: bool
    lines: list[str]
    workdir: Path | None = None


def _checks(a: dict, text: str) -> list[tuple[bool, str, str, bool]]:
    """(ok, says-when-ok, says-when-not, positive) for each content key of an assertion."""
    out = []
    if "contains" in a:
        out.append((a["contains"] in text, f"contains {a['contains']!r}", f"does not contain {a['contains']!r}", True))
    if "regex" in a:
        out.append((bool(re.search(a["regex"], text)), f"matches /{a['regex']}/", f"does not match /{a['regex']}/",
                    True))
    if "not-contains" in a:
        out.append((a["not-contains"] not in text, f"does not contain {a['not-contains']!r}",
                    f"contains {a['not-contains']!r}", False))
    if "not-regex" in a:
        out.append((not re.search(a["not-regex"], text), f"does not match /{a['not-regex']}/",
                    f"matches /{a['not-regex']}/", False))
    return out


def _assert(workdir: Path, a: dict) -> tuple[bool, str]:
    """One [[assert]] (SPEC §5.2). A `path` with glob characters asserts over every file it matches: some file
    must satisfy `contains` and `regex`, and every file must satisfy `not-contains` and `not-regex`."""
    pattern = a["path"]
    is_glob = any(ch in pattern for ch in "*?{")
    if is_glob:
        files = sorted(rel for rel in (p.relative_to(workdir).as_posix() for p in workdir.rglob("*") if p.is_file())
                       if glob_match(pattern, rel))
    else:
        files = [pattern] if (workdir / pattern).is_file() else []
    if "exists" in a and bool(a["exists"]) != bool(files):
        return False, f"{pattern} should {'exist' if a['exists'] else 'not exist'}"
    if not any(k in a for k in ("contains", "regex", "not-contains", "not-regex")):
        return True, f"{pattern} {'exists' if files else 'does not exist'}"
    if not files:
        return False, f"no file matches {pattern}" if is_glob else f"{pattern} was not created"
    results = {f: _checks(a, (workdir / f).read_text(encoding="utf-8", errors="replace")) for f in files}
    for f, checks in results.items():  # negative keys must hold for every file
        bad = next((bad for ok, _, bad, positive in checks if not positive and not ok), None)
        if bad:
            return False, f"{f} {bad}"
    winner = next((f for f, checks in results.items() if all(ok for ok, _, _, pos in checks if pos)), None)
    if winner is None:
        if len(files) == 1:
            return False, f"{files[0]} " + next(bad for ok, _, bad, pos in results[files[0]] if pos and not ok)
        wanted = " and ".join(good for _, good, _, pos in results[files[0]] if pos)
        return False, f"no file matching {pattern} satisfies: {wanted}"
    has_positive = any(k in a for k in ("contains", "regex"))
    where = winner if has_positive or not is_glob else f"every file matching {pattern}"
    return True, f"{where} " + ", ".join(good for _, good, _, _ in results[winner])


EVAL_KEYS = {"task", "fixture", "prompt"}
ASSERT_KEYS = {"path", "exists", "contains", "not-contains", "regex", "not-regex"}
ASSERT_MOVED = {"not_contains": "write not-contains", "not_regex": "write not-regex"}


def read_eval(ins: Guide) -> dict:
    """An eval file (SPEC §5.2), with its keys checked: a misspelled assertion would otherwise pass, quietly."""
    where = f"{ins.ref} ({ins.path})"
    try:
        spec = tomllib.loads(ins.abspath.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise StelaError(f"{where}: {e}") from e
    unknown = unknown_keys(spec, {"eval", "assert"}) or unknown_keys(spec.get("eval", {}), EVAL_KEYS)
    if unknown:
        raise StelaError(f"{where}: unknown keys: {unknown}")
    for n, a in enumerate(spec.get("assert", [])):
        unknown = unknown_keys(a, ASSERT_KEYS, ASSERT_MOVED)
        if unknown or "path" not in a:
            raise StelaError(f"{where}: [[assert]] #{n + 1} " + (f"has unknown keys: {unknown}" if unknown
                                                                 else "needs path"))
    return spec


def run_evals(ws: Workspace, agent: str, only: str | None = None, keep: bool = False) -> list[EvalResult]:
    """Run the workspace's own evals; another stela's only when `only` names it, because an eval's prompt goes to
    an agent that acts with the developer's permissions (SPEC §10.5)."""
    results = []
    for s in ws.stelas:
        for ins in s.guides:
            if ins.kind != "eval" or (only and only not in (ins.ref, s.id)):
                continue
            if s.source != "workspace" and not only:
                continue
            spec = read_eval(ins)
            ev = spec.get("eval", {})
            workdir = Path(tempfile.mkdtemp(prefix="stela-eval-"))
            if ev.get("fixture"):
                fixture = (ins.abspath.parent / ev["fixture"]).resolve()
                if not fixture.is_relative_to(s.root.resolve()) or links_outside(s.root, fixture):
                    raise StelaError(f"{ins.ref}: the fixture reaches outside the stela directory")
                shutil.copytree(fixture, workdir, dirs_exist_ok=True)
            (workdir / "AGENTS.md").write_text(eval_context(s, ins.covers), encoding="utf-8")
            prompt = ev.get("prompt", "").strip()
            prompt_file = workdir / ".stela-prompt.txt"
            prompt_file.write_text(prompt + "\n", encoding="utf-8")
            cmd = [a.replace("{prompt_file}", str(prompt_file)).replace("{prompt}", prompt)
                   .replace("{workdir}", str(workdir)) for a in shlex.split(agent)]
            proc = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, timeout=1800,
                                  env={**os.environ, "STELA_PROMPT": prompt, "STELA_TASK": ev.get("task", "")})
            lines = [] if proc.returncode == 0 else [f"agent exited {proc.returncode}: {proc.stderr.strip()[:300]}"]
            ok = proc.returncode == 0
            for a in spec.get("assert", []):
                passed, msg = _assert(workdir, a)
                ok &= passed
                lines.append(("✓ " if passed else "✗ ") + msg)
            if not keep:
                shutil.rmtree(workdir, ignore_errors=True)
            results.append(EvalResult(ins, ok, lines, workdir if keep else None))
    return results

