"""Running checks (SPEC §9) and evals (SPEC §10)."""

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

from .core import Inscription, StelaError
from .facts import target_facts
from .render import eval_context
from .resolve import Workspace, resolve


@dataclass
class CheckResult:
    ins: Inscription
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


def run_checks(ws: Workspace, files: list[str]) -> list[CheckResult]:
    groups: dict[str, tuple[Inscription, list[str]]] = {}
    for f in files:
        facts = target_facts(ws.root, ws.deps, f, None)
        for d in resolve(ws, facts).by_status("active"):
            if d.ins.kind == "check":
                groups.setdefault(d.ins.ref, (d.ins, []))[1].append(facts.path)
    results = []
    for ins, targets in groups.values():
        src = ins.stela.source
        if src in ("dependency", "overlay") and ins.tool not in ws.checks_allow:
            results.append(CheckResult(ins, targets, "skipped", f"`{ins.tool}` is not in [checks] allow"))
            continue
        exe = shutil.which(ins.tool)
        if not exe:
            results.append(CheckResult(ins, targets, "skipped", f"`{ins.tool}` is not installed"))
            continue
        args: list[str] = []
        for a in ins.args:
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
    ins: Inscription
    passed: bool
    lines: list[str]
    workdir: Path | None = None


def _assert(workdir: Path, a: dict) -> tuple[bool, str]:
    path = workdir / a["path"]
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else None
    if "exists" in a and bool(a["exists"]) != (text is not None):
        return False, f"{a['path']} should {'exist' if a['exists'] else 'not exist'}"
    if text is None and any(k in a for k in ("contains", "not_contains", "regex", "not_regex")):
        return False, f"{a['path']} was not created"
    checks = []
    if "contains" in a:
        checks.append((a["contains"] in text, f"contains {a['contains']!r}", f"does not contain {a['contains']!r}"))
    if "not_contains" in a:
        checks.append((a["not_contains"] not in text, f"does not contain {a['not_contains']!r}",
                       f"contains {a['not_contains']!r}"))
    if "regex" in a:
        checks.append((bool(re.search(a["regex"], text)), f"matches /{a['regex']}/", f"does not match /{a['regex']}/"))
    if "not_regex" in a:
        checks.append((not re.search(a["not_regex"], text), f"does not match /{a['not_regex']}/",
                       f"matches /{a['not_regex']}/"))
    for ok, _, bad in checks:
        if not ok:
            return False, f"{a['path']} {bad}"
    return True, f"{a['path']} " + (", ".join(good for _, good, _ in checks) or "exists")


def run_evals(ws: Workspace, agent: str, only: str | None = None, keep: bool = False) -> list[EvalResult]:
    results = []
    for s in ws.stelae:
        for ins in s.inscriptions:
            if ins.kind != "eval" or (only and only not in (ins.ref, s.id)):
                continue
            spec = tomllib.loads(ins.abspath.read_text(encoding="utf-8"))
            ev = spec.get("eval", {})
            workdir = Path(tempfile.mkdtemp(prefix="stela-eval-"))
            if ev.get("fixture"):
                fixture = (ins.abspath.parent / ev["fixture"]).resolve()
                if not fixture.is_relative_to(s.root.resolve()):
                    raise StelaError(f"{ins.ref}: fixture escapes the stela directory")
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
