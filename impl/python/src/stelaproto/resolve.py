"""Discovery, selection, precedence and the lock file (SPEC §3.1, §5, §6, §7)."""

from __future__ import annotations

import hashlib
import json
import subprocess
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .core import (Inscription, Stela, StelaError, glob_match, lang_globs, load_stela, short_name,
                   vers_contains)
from .facts import Dep, Facts, dependency_stela_dir, workspace_deps

RANK = {"overlay": 100, "dependency": 200, "use": 300, "workspace": 1000}
SKIP_DIRS = {".git", ".stela", "node_modules", "target", "build", "dist", ".venv", "venv", "__pycache__", ".gradle"}


@dataclass
class Workspace:
    root: Path
    stela: Stela | None
    stelae: list[Stela]
    deps: dict[str, Dep]
    warnings: list[str] = field(default_factory=list)
    skipped: list[tuple[Stela, str]] = field(default_factory=list)  # overlays that did not apply

    @property
    def targets(self) -> list[str]:
        return self.stela.render_targets if self.stela else ["agents-md"]

    @property
    def checks_allow(self) -> list[str]:
        return self.stela.checks_allow if self.stela else []

    @property
    def vendor(self) -> bool:
        return bool(self.stela and self.stela.render_vendor)


@dataclass
class Decision:
    ins: Inscription
    status: str  # dynamic: active | excluded; static: global | scoped | conditional | excluded
    reason: str = ""
    globs: list[str] = field(default_factory=list)
    condition: str = ""


@dataclass
class Resolution:
    decisions: list[Decision]
    errors: list[str]
    warnings: list[str]

    def by_status(self, *statuses: str) -> list[Decision]:
        return [d for d in self.decisions if d.status in statuses]


# ------------------------------------------------------------------ discovery

def _git(*args: str, check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=check)


def _git_location(root: Path, url: str, rev: str, fetch: bool, pinned: str | None) -> tuple[Path, str]:
    """Check out a git source in .stela/cache: the commit pinned in stela.lock, or else what `rev` names now."""
    dest = root / ".stela" / "cache" / "git" / hashlib.sha256(url.encode()).hexdigest()[:16]
    fresh = False
    if not (dest / ".git").is_dir():
        if not fetch:
            raise StelaError(f"{url} is not fetched yet; run `stela sync`")
        dest.parent.mkdir(parents=True, exist_ok=True)
        ignore = root / ".stela" / ".gitignore"
        if not ignore.exists():  # keep the cache out of git even if this sync fails before rendering
            ignore.write_text("*\n")
        r = _git("clone", "--quiet", "--no-checkout", url, str(dest))
        if r.returncode:
            raise StelaError(f"cannot clone {url}: {r.stderr.strip()}")
        fresh = True

    def resolve(ref: str) -> str | None:
        r = _git("-C", str(dest), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
        return r.stdout.strip() if r.returncode == 0 else None

    if pinned:
        commit = resolve(pinned)
        if not commit and fetch:
            _git("-C", str(dest), "fetch", "--quiet", "--tags", "--force", "origin")
            commit = resolve(pinned)
        if not commit:
            raise StelaError(f"{url}: the commit {pinned[:12]} locked in stela.lock is gone; run `stela update`")
    else:
        if fetch and not fresh:
            _git("-C", str(dest), "fetch", "--quiet", "--tags", "--force", "origin")
        commit = next(filter(None, (resolve(ref) for ref in (f"refs/tags/{rev}", f"refs/remotes/origin/{rev}", rev))), None)
        if not commit:
            raise StelaError(f"{url}: no tag, branch or commit named {rev!r}")
    _git("-C", str(dest), "checkout", "--quiet", "--force", commit, check=True)
    return dest, commit


def read_pins(root: Path) -> dict[str, tuple[str, str]]:
    """git url -> (requested rev, locked commit), from an existing stela.lock."""
    try:
        data = tomllib.loads((root / "stela.lock").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    return {e["git"]: (e.get("rev", ""), e["commit"]) for e in data.get("stela", []) if "git" in e and "commit" in e}


def _locate(root: Path, loc: dict, fetch: bool, pins: dict[str, tuple[str, str]]) -> tuple[Path, str, dict]:
    if "git" in loc:
        url, rev = loc["git"], loc["rev"]
        pin = pins.get(url)
        d, commit = _git_location(root, url, rev, fetch, pin[1] if pin and pin[0] == rev else None)
        return d, f"{url}@{commit}", {"git": url, "rev": rev, "commit": commit}
    d = (root / loc["path"]).resolve()
    if not (d / "stela.toml").is_file() and not d.is_dir():
        raise StelaError(f"{loc['path']}: no such directory")
    return d, loc["path"], {}


def _nested_manifests(root: Path):
    for path in sorted(root.rglob("stela.toml")):
        rel = path.parent.relative_to(root)
        if rel.parts and not (set(rel.parts) & SKIP_DIRS):
            yield path, rel


def load_workspace(root: Path, fetch: bool = True, update: bool = False) -> Workspace:
    """Discover every stela. Git sources stay on the commits in stela.lock unless `update` is true."""
    root = Path(root).resolve()
    pins = {} if update else read_pins(root)
    deps = workspace_deps(root)
    stelae: list[Stela] = []
    warnings: list[str] = []
    skipped: list[tuple[Stela, str]] = []

    def add(s: Stela, rank: int, origin: str) -> Stela:
        s.rank, s.origin, s.order = rank, origin, len(stelae)
        warnings.extend(s.warnings)
        stelae.append(s)
        return s

    ws_stela = None
    if (root / "stela.toml").is_file():
        ws_stela = add(load_stela(root / "stela.toml", "workspace"), RANK["workspace"], "stela.toml")
    for path, rel in _nested_manifests(root):
        s = add(load_stela(path, "workspace"), RANK["workspace"] + len(rel.parts), rel.as_posix() + "/stela.toml")
        s.subdir = rel.as_posix()
        if s.uses or s.overlays:
            warnings.append(f"{s.origin}: [[use]] and [[overlay]] are only honored in the workspace root stela")

    if ws_stela:
        for i, loc in enumerate(ws_stela.uses):
            d, origin, git = _locate(root, loc, fetch, pins)
            s = add(load_stela(d / "stela.toml", "use"), RANK["use"] + i, origin)
            s.git = git
            if s.uses or s.overlays:
                warnings.append(f"{origin}: [[use]] and [[overlay]] inside a used stela are ignored in 0.1")

    shipped = set()
    for purl, dep in sorted(deps.items()):
        d = dependency_stela_dir(root, dep)
        if not d:
            continue
        s = load_stela(d / "stela.toml", "dependency")
        if s.id != purl:
            warnings.append(f"{dep.origin}: package ships a stela with id {s.id}, expected {purl}; ignored")
            continue
        s.version = dep.version
        add(s, RANK["dependency"], (dep.location.relative_to(root).as_posix()
                                    if dep.location and dep.location.is_relative_to(root) else str(dep.location)))
        shipped.add(purl)

    if ws_stela:
        for loc in ws_stela.overlays:
            d, origin, git = _locate(root, loc, fetch, pins)
            claimed: set[str] = set()
            for path in sorted(d.rglob("stela.toml")):
                s = load_stela(path, "overlay")
                dep = deps.get(s.describes)
                if not dep:
                    continue
                if s.describes in shipped:
                    skipped.append((s, f"{short_name(s.describes)} ships its own stela"))
                    continue
                if not vers_contains(s.versions, dep.version):
                    skipped.append((s, f"overlay is for versions {s.versions}, installed {dep.version}"))
                    continue
                if s.describes in claimed:
                    warnings.append(f"{path}: a second overlay for {s.describes} matched; ignored")
                    continue
                claimed.add(s.describes)
                add(s, RANK["overlay"], f"{origin}/{path.parent.relative_to(d).as_posix()}")
                s.git = git

    stelae.sort(key=lambda s: (s.rank, s.order))
    return Workspace(root, ws_stela, stelae, deps, warnings, skipped)


# ------------------------------------------------------------------ selection

def _package_of(s: Stela) -> str | None:
    return (s.describes or s.id) if s.source in ("dependency", "overlay") else None


def evaluate(ins: Inscription, ws: Workspace, facts: Facts | None) -> Decision:
    """Dynamic resolution when `facts` is given, static projection when it is None (SPEC §5.5)."""
    static = facts is None
    s, w = ins.stela, ins.when
    why: list[str] = []
    conditions: list[str] = []
    globs: list[str] = []

    def excluded(reason: str) -> Decision:
        return Decision(ins, "excluded", reason)

    if ins.kind == "eval":
        return excluded("evals are run, not loaded")
    if "." in ins.kind:
        return excluded(f"unknown extension kind {ins.kind}")

    pkg = _package_of(s)
    if pkg:
        why.append(f"{short_name(pkg)} {ws.deps[pkg].version} is installed")

    if w.deps:
        matched, pending, misses = None, [], []
        for sel in w.deps:
            dep = ws.deps.get(sel.purl)
            if not dep:
                misses.append(f"{short_name(sel.purl)} is not installed")
            elif not vers_contains(sel.versions, dep.version):
                misses.append(f"{short_name(sel.purl)} {dep.version} is outside {sel.versions}")
            elif sel.scope == "import" and static:
                pending.append(short_name(sel.purl))
            elif sel.scope == "import" and sel.purl not in facts.imports:
                misses.append(f"target does not import {short_name(sel.purl)}" if facts.path else "needs a target file")
            else:
                matched = (sel, dep)
                break
        if matched:
            sel, dep = matched
            why.append(("imports " if sel.scope == "import" else "") + f"{short_name(sel.purl)} {dep.version}")
        elif pending:
            conditions.append("working on a file that imports " + " or ".join(pending))
        else:
            return excluded("; ".join(misses))

    if w.imported:
        if static:
            conditions.append(f"working on a file that imports {short_name(pkg)}")
        elif pkg not in facts.imports:
            return excluded(f"target does not import {short_name(pkg)}" if facts.path else "needs a target file")
        else:
            why.append(f"target imports {short_name(pkg)}")

    prefix = f"{s.subdir}/" if s.subdir else ""
    rel = None
    if not static:
        if s.subdir and not (facts.path or "").startswith(prefix):
            return excluded(f"target is outside {s.subdir}/")
        rel = facts.path[len(prefix):] if facts.path else None

    note = ""
    if w.langs:
        if static:
            globs = [prefix + g for g in lang_globs(w.langs)]
        elif not (facts.langs & set(w.langs)):
            return excluded(f"target language is not {' or '.join(w.langs)}" if rel else "needs a target file")
        else:
            why.append("lang " + "/".join(sorted(facts.langs & set(w.langs))))

    if w.paths:
        if static:
            note = f"only {'/'.join(w.langs)} files" if w.langs else ""
            globs = [prefix + g.lstrip("/") for g in w.paths]
        elif not rel or not any(glob_match(g, rel) for g in w.paths):
            return excluded(f"path does not match {', '.join(w.paths)}" if rel else "needs a target file")
        else:
            why.append("path matches " + next(g for g in w.paths if glob_match(g, rel)))
    if static and s.subdir and not globs:
        globs = [prefix + "**"]

    if w.tasks:
        if static:
            conditions.append("the task is " + " or ".join(w.tasks))
        elif facts.task not in w.tasks:
            return excluded(f"only for task {' or '.join(w.tasks)}")
        else:
            why.append(f"task is {facts.task}")

    if static:
        if conditions:
            return Decision(ins, "conditional", "", globs, " and ".join(conditions + ([note] if note else [])))
        if globs:
            return Decision(ins, "scoped", "", globs, note)
        return Decision(ins, "global", "; ".join(why) or "applies everywhere")
    return Decision(ins, "active", "; ".join(why) or "applies everywhere")


def resolve(ws: Workspace, facts: Facts | None = None) -> Resolution:
    decisions = [evaluate(i, ws, facts) for s in ws.stelae for i in s.inscriptions]
    for s, reason in ws.skipped:
        decisions.extend(Decision(i, "excluded", reason) for i in s.inscriptions if i.kind != "eval")
    errors: list[str] = []
    warnings = list(ws.warnings)
    by_ref = {d.ins.ref: d for d in decisions if d.ins.stela.rank}
    for d in sorted(decisions, key=lambda d: -d.ins.stela.rank):
        if d.status == "excluded" or not d.ins.stela.rank:
            continue
        for ref in d.ins.overrides:
            target = by_ref.get(ref)
            if not target:
                warnings.append(f"{d.ins.ref} overrides {ref}, which is not present")
            elif target.ins.stela.rank >= d.ins.stela.rank:
                errors.append(f"{d.ins.ref} cannot override {ref}: it has equal or higher precedence")
            elif target.ins.locked:
                errors.append(f"{d.ins.ref} cannot override {ref}: it is locked")
            elif target.status != "excluded":
                target.status, target.reason = "excluded", f"overridden by {d.ins.ref}"
    decisions.sort(key=lambda d: (d.ins.stela.rank, d.ins.stela.order, d.ins.index))
    return Resolution(decisions, errors, warnings)


# ------------------------------------------------------------------ lock (SPEC §7)

def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stela_digest(s: Stela) -> str:
    files: dict[str, str] = {}
    for ins in s.inscriptions:
        p = s.root / ins.path
        for f in ([x for x in p.rglob("*") if x.is_file()] if p.is_dir() else [p] if p.is_file() else []):
            files[f.relative_to(s.root).as_posix()] = _sha(f.read_bytes())
    lines = [f"stela.toml {_sha(s.manifest_path.read_bytes())}"]
    lines += [f"{k} {v}" for k, v in sorted(files.items())]
    return "sha256:" + _sha("\n".join(lines).encode())


def render_lock(ws: Workspace) -> str:
    out = ["# Generated by stela. Do not edit.", "lock-version = 1"]
    for s in sorted(ws.stelae, key=lambda s: (s.rank, s.id)):
        out += ["", "[[stela]]", f"id = {json.dumps(s.id)}"]
        if s.version:
            out.append(f"version = {json.dumps(s.version)}")
        out.append(f"source = {json.dumps(s.source)}")
        for key in ("git", "rev", "commit"):
            if s.git.get(key):
                out.append(f"{key} = {json.dumps(s.git[key])}")
        out += [f"origin = {json.dumps(s.origin)}",
                f"digest = {json.dumps(stela_digest(s))}",
                "inscriptions = [" + ", ".join(json.dumps(i.id) for i in s.inscriptions) + "]"]
    return "\n".join(out) + "\n"
