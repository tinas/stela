"""Discovery, selection, precedence and the lock file (SPEC §7, §8, §10)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .core import (ROOT_ONLY_KEYS, Inscription, Stela, StelaError, glob_match, lang_globs, load_stela, parse_vers,
                   short_name, slug, split_purl, vers_contains)
from .facts import Dep, Facts, dependency_stela_dir, dependency_warnings, workspace_deps

RANK = {"overlay": 100, "dependency": 200, "use": 300, "workspace": 1000}
LOCK_VERSION = 1
SKIP_DIRS = {"node_modules", "vendor", "target", "build", "dist", "venv", "__pycache__"}  # and every hidden directory
GIT_PROTOCOLS = ["-c", "protocol.allow=never", "-c", "protocol.https.allow=always", "-c", "protocol.ssh.allow=always",
                 "-c", "protocol.file.allow=always"]  # never ext::, which runs commands, or unencrypted git://


@dataclass
class Workspace:
    root: Path
    stela: Stela | None
    stelas: list[Stela]
    deps: dict[str, Dep]
    warnings: list[str] = field(default_factory=list)
    skipped: list[tuple[Stela, str]] = field(default_factory=list)  # overlays that did not apply, blocked stelas
    labelers: list = field(default_factory=list)

    @property
    def targets(self) -> list[str]:
        return self.stela.render_targets if self.stela else ["agents-md"]

    @property
    def checks_allow(self) -> dict[str, list[str]]:
        return self.stela.checks_allow if self.stela else {}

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
    # Never prompt for credentials: hooks and CI have nobody to answer, and would hang.
    return subprocess.run(["git", *GIT_PROTOCOLS, *args], capture_output=True, text=True, check=check,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})


def _verify_signature(dest: Path, url: str, rev: str, commit: str, signers: Path) -> None:
    """The locked commit, or the tag `rev` names when it points to that commit, must carry an SSH signature by a
    key in `signers`, an allowed-signers file (SPEC §10.3)."""
    trusted = ["-c", f"gpg.ssh.allowedSignersFile={signers}", "-C", str(dest)]
    if _git(*trusted, "verify-commit", commit).returncode == 0:
        return
    tag = _git("-C", str(dest), "rev-parse", "--verify", "--quiet", f"refs/tags/{rev}^{{commit}}").stdout.strip()
    if tag == commit and _git(*trusted, "verify-tag", f"refs/tags/{rev}").returncode == 0:
        return
    raise StelaError(f"{url}@{commit[:12]}: neither the commit nor the tag {rev!r} is signed by a key in "
                     f"{signers.name} ([trust] signers)")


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
        r = _git("clone", "--quiet", "--no-checkout", "--", url, str(dest))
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
    """git url -> (requested rev, locked commit), from an existing stela.lock: stelas and labelers."""
    try:
        data = tomllib.loads((root / "stela.lock").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}
    if data.get("lock-version", LOCK_VERSION) != LOCK_VERSION:
        raise StelaError(f"stela.lock has lock-version {data.get('lock-version')!r}, which this resolver does not know "
                         f"(it writes {LOCK_VERSION}); use a newer resolver. The lock was not changed.")
    entries = data.get("stela", []) + data.get("labeler", [])
    return {e["git"]: (e.get("rev", ""), e["commit"]) for e in entries if "git" in e and "commit" in e}


def _locate(root: Path, loc: dict, fetch: bool, pins: dict[str, tuple[str, str]],
            signers: Path | None = None) -> tuple[Path, str, dict]:
    """Where a [[use]], [[overlay]] or [[labeler]] entry is: a git source checked out in .stela/cache (signed by
    `signers`, when given), or a local path."""
    if "git" in loc:
        url, rev = loc["git"], loc["rev"]
        pin = pins.get(url)
        d, commit = _git_location(root, url, rev, fetch, pin[1] if pin and pin[0] == rev else None)
        if signers:
            _verify_signature(d, url, rev, commit, signers)
        return d, f"{url}@{commit}", {"git": url, "rev": rev, "commit": commit}
    d = (root / loc["path"]).resolve()
    if not (d / "stela.toml").is_file() and not d.is_dir():
        raise StelaError(f"{loc['path']}: no such directory")
    return d, loc["path"], {}


def _nested_manifests(root: Path, skip: list[Path]):
    """Nested workspace stelas: not in hidden or dependency directories, nor in a [[use]] or [[overlay]] path."""
    for path in sorted(root.rglob("stela.toml")):
        rel = path.parent.relative_to(root)
        if not rel.parts or set(rel.parts) & SKIP_DIRS or any(p.startswith(".") for p in rel.parts):
            continue
        if any(path.parent.resolve().is_relative_to(d) for d in skip):
            continue
        yield path, rel


def trusted(purl: str, patterns: list[str]) -> bool:
    """Whether [trust] packages lists the package: a purl, or a prefix ending in `*`."""
    return any(purl == p or (p.endswith("*") and purl.startswith(p[:-1])) for p in patterns)


def label(purl: str, dep: Dep) -> str:
    """`@acme/ui-kit 2.0.0`"""
    return f"{short_name(purl)} {dep.version}"


def load_workspace(root: Path, fetch: bool = True, update: bool = False) -> Workspace:
    """Discover every stela. Git sources stay on the commits in stela.lock unless `update` is true."""
    root = Path(root).resolve()
    pins = {} if update else read_pins(root)
    manifest = root / "stela.toml"
    head = load_stela(manifest, "workspace") if manifest.is_file() else None
    deps = workspace_deps(root, head.facts_sbom if head else None)
    stelas: list[Stela] = []
    warnings: list[str] = dependency_warnings(root, deps)
    skipped: list[tuple[Stela, str]] = []

    def add(s: Stela, rank: int, origin: str) -> Stela:
        s.rank, s.origin, s.order = rank, origin, len(stelas)
        warnings.extend(s.warnings)
        stelas.append(s)
        return s

    ws_stela = add(head, RANK["workspace"], "stela.toml") if head else None
    signers = (root / head.trust_signers).resolve() if head and head.trust_signers else None
    if signers and not signers.is_file():
        raise StelaError(f"[trust] signers: {head.trust_signers} does not exist")
    local = [(root / loc["path"]).resolve() for loc in (head.uses + head.overlays if head else []) if "path" in loc]
    for path, rel in _nested_manifests(root, local):
        s = add(load_stela(path, "workspace"), RANK["workspace"] + len(rel.parts), rel.as_posix() + "/stela.toml")
        s.subdir = rel.as_posix()
        if s.uses or s.overlays:
            warnings.append(f"{s.origin}: [[use]] and [[overlay]] are only honored in the workspace root stela")

    if ws_stela:
        for i, loc in enumerate(ws_stela.uses):
            d, origin, git = _locate(root, loc, fetch, pins, signers)
            s = add(load_stela(d / "stela.toml", "use"), RANK["use"] + i, origin)
            s.git = git
            if s.uses or s.overlays:
                warnings.append(f"{origin}: [[use]] and [[overlay]] are only honored in the workspace root stela")

    shipped = set()
    untrusted = []
    for purl, dep in sorted(deps.items()):
        d = dependency_stela_dir(root, dep)
        if not d:
            continue
        if not trusted(purl, ws_stela.trust_packages if ws_stela else []):
            untrusted.append(short_name(purl))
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
            d, origin, git = _locate(root, loc, fetch, pins, signers)
            claimed: set[str] = set()
            for path in sorted(d.rglob("stela.toml")):
                s = load_stela(path, "overlay")
                dep = deps.get(s.describes)
                if not dep:
                    continue
                if s.describes in shipped:  # the package's own stela speaks for it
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

    if untrusted:
        warnings.append(f"{', '.join(untrusted)} ship{'s' if len(untrusted) == 1 else ''} guidance that is left out, "
                        "because [trust] packages does not list them")
    for s in stelas:
        extra = sorted(s.tables & ROOT_ONLY_KEYS) if s is not ws_stela else []
        if extra and s.source != "use":   # a used stela's [[use]] already has its own warning
            warnings.append(f"{s.origin}: {', '.join(extra)} only apply in the workspace root stela; ignored")
    ids: dict[str, str] = {}
    for s in stelas:
        if s.id in ids:
            raise StelaError(f"two stelas have the id {s.id}: {ids[s.id]} and {s.origin}")
        ids[s.id] = s.origin
    _no_shared_files(stelas)

    labelers = _load_labelers(root, ws_stela, fetch, pins, signers) if ws_stela else []
    for s in list(stelas):
        s.labels = _labels_for(s, labelers, deps) if s.source != "workspace" else []
        blocked = [lab for lab in s.labels if lab[0] in ws_stela.labels_block]
        if blocked:
            value, by, note = blocked[0]
            reason = f"labeled {value} by {by}" + (f": {note}" if note else "")
            warnings.append(f"{s.id}: {reason}; its guidance is left out ([labels] block)")
            stelas.remove(s)
            skipped.append((s, reason))
    stelas.sort(key=lambda s: (s.rank, s.id, s.order))  # equal precedence: by stela id (SPEC §7.6)
    return Workspace(root, ws_stela, stelas, deps, warnings, skipped, labelers)


def _no_shared_files(stelas: list[Stela]) -> None:
    """Different stelas must never write the same delivered file (SPEC §9): `pkg:npm/acme-ui-kit` and
    `pkg:npm/@acme/ui-kit` would share `.stela/pkg-npm-acme-ui-kit/`, and the later would replace the other."""
    seen: dict[str, str] = {}
    for s in stelas:   # lower case: macOS and Windows file systems ignore case
        names = [f".stela/{slug(s.id).lower()}/"] if s.source != "workspace" else []
        names += [f"stela-{slug(i.ref).lower()}.*" for i in s.inscriptions]
        for name in names:
            if seen.get(name, s.id) != s.id:
                raise StelaError(f"{seen[name]} and {s.id} would write the same files ({name}); "
                                 "a resolver cannot deliver both")
            seen[name] = s.id


# ------------------------------------------------------------------ labels (SPEC §10.4)

@dataclass
class Labeler:
    name: str
    origin: str
    git: dict
    digest: str
    labels: list[dict]


def _load_labelers(root: Path, ws_stela: Stela, fetch: bool, pins: dict, signers: Path | None) -> list[Labeler]:
    out = []
    for loc in ws_stela.labelers:
        d, origin, git = _locate(root, loc, fetch, pins, signers)
        path = d / "labels.toml"
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as e:
            raise StelaError(f"{origin}: cannot read labels.toml: {e}") from e
        name = (data.get("labeler") or {}).get("name") or loc.get("git") or loc.get("path")
        labels = []
        for n, raw in enumerate(data.get("label") or []):
            if not isinstance(raw, dict) or not isinstance(raw.get("stela"), str) or not isinstance(raw.get("value"), str):
                raise StelaError(f"{origin}: label #{n + 1} needs stela and value")
            parse_vers(raw.get("versions", "*"))
            labels.append({**raw, "stela": split_purl(raw["stela"])[0]})
        out.append(Labeler(name, origin, git, "sha256:" + _sha(path.read_bytes()), labels))
    return out


def _labels_for(s: Stela, labelers: list[Labeler], deps: dict[str, Dep]) -> list[tuple[str, str, str]]:
    """Labels that apply to `s`. `versions` is matched against the installed package for dependency and overlay
    stelas, and against the stela's own `version` for used stelas."""
    package = deps.get(s.describes or s.id) if s.source in ("dependency", "overlay") else None
    version = package.version if package else (s.version or "0")
    out, digest = [], None
    for labeler in labelers:
        for lab in labeler.labels:
            if lab["stela"] != s.id or not vers_contains(lab.get("versions", "*"), version):
                continue
            if lab.get("digest"):
                digest = digest or stela_digest(s)
                if lab["digest"] != digest:
                    continue
            out.append((lab["value"], labeler.name, lab.get("note", "")))
    return out


# ------------------------------------------------------------------ selection

def _package_of(s: Stela) -> str | None:
    return (s.describes or s.id) if s.source in ("dependency", "overlay") else None


def evaluate(ins: Inscription, ws: Workspace, facts: Facts | None) -> Decision:
    """Dynamic resolution when `facts` is given, static projection when it is None (SPEC §7.2, §7.3)."""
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
    if ins.hidden and s.source in ("dependency", "overlay"):
        return excluded(f"{ins.hidden}, which agents read and reviewers do not see")

    pkg = _package_of(s)
    if pkg:
        why.append(f"{label(pkg, ws.deps[pkg])} is installed")
    why += [f"labeled {value} by {by}" for value, by, _ in s.labels]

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
            why.append(("imports " if sel.scope == "import" else "") + label(sel.purl, dep))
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
    decisions = [evaluate(i, ws, facts) for s in ws.stelas for i in s.inscriptions]
    reported = {d.ins.ref for d in decisions}
    for s, reason in ws.skipped:   # each ref once, even when several overlays for one package did not apply
        for i in s.inscriptions:
            if i.kind != "eval" and i.ref not in reported:
                reported.add(i.ref)
                decisions.append(Decision(i, "excluded", reason))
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


# ------------------------------------------------------------------ lock (SPEC §8)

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
    out = ["# Generated by stela. Do not edit.", f"lock-version = {LOCK_VERSION}"]
    for s in sorted(ws.stelas, key=lambda s: (s.rank, s.id)):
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
    for lb in ws.labelers:
        out += ["", "[[labeler]]", f"name = {json.dumps(lb.name)}"]
        out += [f"{key} = {json.dumps(lb.git[key])}" for key in ("git", "rev", "commit") if lb.git.get(key)]
        out += [f"origin = {json.dumps(lb.origin)}", f"digest = {json.dumps(lb.digest)}"]
    return "\n".join(out) + "\n"


def lock_entries(text: str) -> dict[str, dict] | None:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None
    return {e.get("id", "?"): e for e in data.get("stela", []) if isinstance(e, dict)}


def lock_changes(old: str | None, new: str, deps: dict[str, Dep] | None = None) -> list[str]:
    """How the committed stela.lock (`old`) differs from what resolution produces now (`new`), one line each."""
    if old is None:
        return ["there is no stela.lock yet"]
    before, after = lock_entries(old), lock_entries(new)
    if before is None:
        return ["stela.lock cannot be parsed"]
    named = lambda e: f"{e.get('id')}" + (f" {e['version']}" if e.get("version") else "")
    out = []
    for sid, e in before.items():
        if sid in after:
            continue
        if e.get("source") in ("dependency", "overlay") and deps is not None and sid not in deps:
            out.append(f"{named(e)}: in stela.lock, but the package is not installed")
        else:
            out.append(f"{named(e)}: in stela.lock, but not found now")
    for sid, e in after.items():
        if sid not in before:
            out.append(f"{named(e)}: found now, but not in stela.lock")
            continue
        b = before[sid]
        if b.get("version") != e.get("version"):
            out.append(f"{sid}: {b.get('version') or 'no version'} in stela.lock, {e.get('version') or 'no version'} now")
        elif b.get("commit") != e.get("commit"):
            out.append(f"{sid}: commit {str(b.get('commit'))[:12]} in stela.lock, {str(e.get('commit'))[:12]} now")
        elif b.get("digest") != e.get("digest"):
            out.append(f"{sid}: " + ("its stela.toml or the files it lists changed" if e.get("source") == "workspace"
                                     else "its content changed under the same version" if e.get("version")
                                     else "its content changed"))
    labelers = lambda text: {(e.get("name"), e.get("commit"), e.get("digest")) for e in
                             (tomllib.loads(text).get("labeler") or [])}
    try:
        if labelers(old) != labelers(new):
            out.append("the labelers or their labels changed")
    except tomllib.TOMLDecodeError:
        pass
    if not out and old != new:
        out.append("stela.lock differs in order or origin only")
    return out
