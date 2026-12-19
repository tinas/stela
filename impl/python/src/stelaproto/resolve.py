"""Discovery, selection, precedence and the lock file (SPEC §7, §8, §10)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .core import AGENTS, Guide, Stela, StelaError, glob_match, load_stela, short_name, slug, vers_contains
from .facts import Dep, Facts, dependency_stela_dir, dependency_warnings, workspace_deps

# Precedence is the order of declaration (SPEC §7.4): [[use]] entry i ranks ENTRY * (i + 1), and the
# workspace's own stela comes last.
ENTRY, WORKSPACE = 1000, 10 ** 9
LOCK_VERSION = 2
GIT_PROTOCOLS = ["-c", "protocol.allow=never", "-c", "protocol.https.allow=always", "-c", "protocol.ssh.allow=always",
                 "-c", "protocol.file.allow=always"]  # never ext::, which runs commands, or unencrypted git://


@dataclass
class Workspace:
    root: Path
    stela: Stela | None
    stelas: list[Stela]
    deps: dict[str, Dep]
    warnings: list[str] = field(default_factory=list)
    skipped: list[tuple[Stela, str]] = field(default_factory=list)  # stelas that a label blocks
    labelers: list = field(default_factory=list)
    installed: int = 0   # files `stela install` put in .stela/

    @property
    def agents(self) -> list[str]:
        return self.stela.render_agents if self.stela else list(AGENTS)


@dataclass
class Decision:
    ins: Guide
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
                     f"{signers.name} ([security] signers)")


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
            ignore.write_text("cache/\n")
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


def _read_lock(root: Path) -> dict:
    try:
        return tomllib.loads((root / "stela.lock").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def read_pins(root: Path) -> dict[str, str]:
    """[[use]] from -> locked commit, from an existing stela.lock. A lock of spec 0.1 (lock-version 1) pins
    nothing: `stela sync` rewrites it."""
    data = _read_lock(root)
    version = data.get("lock-version", LOCK_VERSION)
    if version == 1:
        return {}
    if version != LOCK_VERSION:
        raise StelaError(f"stela.lock has lock-version {version!r}, which this resolver does not know "
                         f"(it writes {LOCK_VERSION}); use a newer resolver. The lock was not changed.")
    return {e["from"]: e["commit"] for e in data.get("source", []) if isinstance(e, dict) and "from" in e
            and "commit" in e}


def _locate(root: Path, entry: dict, fetch: bool, pins: dict[str, str],
            signers: Path | None = None) -> tuple[Path, str, str]:
    """(directory, origin, commit) of a [[use]] repository or folder: a repository checked out in .stela/cache
    at the commit stela.lock pins, or else at what its tag names now (signed by `signers`, when given)."""
    if entry["kind"] == "repo":
        url, rev = entry["url"], entry["rev"]
        d, commit = _git_location(root, url, rev, fetch, pins.get(entry["from"]))
        if signers:
            _verify_signature(d, url, rev, commit, signers)
        return d, f"{url}@{commit}", commit
    d = (root / entry["path"]).resolve()
    if not d.is_dir():
        raise StelaError(f"{entry['from']}: no such folder")
    return d, entry["path"], ""


def matches(purl: str, pattern: str) -> bool:
    """Whether a [[use]] from of installed packages names the package: its purl, or a prefix ending in `*`."""
    return purl == pattern or (pattern.endswith("*") and purl.startswith(pattern[:-1]))


def label(purl: str, dep: Dep) -> str:
    """`@acme/ui-kit 2.0.0`"""
    return f"{short_name(purl)} {dep.version}"


def allow_line(s: Stela, tool: str) -> str:
    """What lets a source's checks run `tool`: the line for its [[use]] entry, with the arguments its stela
    suggests. Only the workspace runs a command (SPEC §10.1), so a person reads them and adds the line."""
    args = next((g.args for g in s.guides if g.kind == "check" and g.tool == tool and g.args), None)
    line = f"checks.{tool} = {json.dumps(args)}" if args else f"checks.{tool} = [...]"
    return (f"To run them, add to the [[use]] entry with from = {json.dumps(s.via)}: {line}"
            + (" (the arguments its stela suggests: read them first, they run on this machine)" if args else
               f" (the arguments {tool} needs; {{path}} is the check's file and {{files}} the files checked)"))


def load_workspace(root: Path, fetch: bool = True, update: bool = False) -> Workspace:
    """Read the workspace's stela.toml and every source it declares (SPEC §7.1). Repositories stay on the commits
    in stela.lock unless `update` is true."""
    root = Path(root).resolve()
    pins = {} if update else read_pins(root)
    manifest = root / "stela.toml"
    head = load_stela(manifest, "workspace") if manifest.is_file() else None
    deps = workspace_deps(root, head.facts_sbom if head else [])
    stelas: list[Stela] = []
    warnings: list[str] = dependency_warnings(root, deps)
    skipped: list[tuple[Stela, str]] = []

    def add(s: Stela, rank: int, origin: str) -> Stela:
        s.rank, s.origin, s.order = rank, origin, len(stelas)
        warnings.extend(s.warnings)
        stelas.append(s)
        return s

    ws_stela = add(head, WORKSPACE, "stela.toml") if head else None
    signers = (root / head.signers).resolve() if head and head.signers else None
    if signers and not signers.is_file():
        raise StelaError(f"security.signers: {head.signers} does not exist")

    # [[use]], in order. A repository or folder is described by the stela.toml at its root, which says what it
    # provides: its own guidance and its labels (SPEC §4).
    packages: list[tuple[int, dict]] = []                  # (rank, entry) of entries that name installed packages
    labelers: list[Labeler] = []
    for i, entry in enumerate(ws_stela.uses if ws_stela else []):
        rank = ENTRY * (i + 1)
        if entry["kind"] == "packages":
            packages.append((rank, entry))
            continue
        d, origin, commit = _locate(root, entry, fetch, pins, signers)
        if not (d / "stela.toml").is_file():
            raise StelaError(f"{entry['from']}: has no stela.toml at its root. A source's stela.toml declares what "
                             "it provides: its [[guide]] tables and its [[label]] tables")
        s = load_stela(d / "stela.toml", "use")
        if entry["kind"] == "repo" and s.id != entry["base"]:
            raise StelaError(f"{entry['from']}: its stela.toml says id = \"{s.id}\", but a repository's stela is "
                             f"named by the purl it is used by: id = \"{entry['base']}\"")
        s.version, s.commit, s.via, s.allow = entry.get("rev"), commit, entry["from"], entry["checks"]
        s.checks_off = entry["checks_off"]
        add(s, rank, origin)
        if s.declared_labels:
            labelers.append(Labeler(s.id, s.declared_labels))

    untrusted = []
    for purl, dep in sorted(deps.items()):
        d = dependency_stela_dir(root, dep)
        if not d:
            continue
        named = [(rank, e) for rank, e in packages if matches(purl, e["pattern"])]
        if not named:
            untrusted.append(short_name(purl))
            continue
        rank, entry = named[-1]   # named by several entries: the later one, as everywhere
        try:
            s = load_stela(d / "stela.toml", "package")
        except StelaError as e:   # a package release can never stop resolution (SPEC §7.1)
            warnings.append(f"{label(purl, dep)} ships a stela this resolver cannot read, so its guidance is left "
                            f"out: {e}")
            continue
        if s.id != purl:
            warnings.append(f"{dep.origin}: package ships a stela with id {s.id}, expected {purl}; ignored")
            continue
        s.version, s.via, s.allow = dep.version, entry["from"], entry["checks"]
        s.checks_off = entry["checks_off"]
        add(s, rank, (dep.location.relative_to(root).as_posix()
                      if dep.location and dep.location.is_relative_to(root) else str(dep.location)))

    if untrusted:
        warnings.append(f"{', '.join(untrusted)} ship{'s' if len(untrusted) == 1 else ''} guidance that is left out, "
                        "because no [[use]] from names them")
    ids: dict[str, str] = {}
    for s in stelas:
        if s.id in ids:
            raise StelaError(f"two stelas have the id {s.id}: {ids[s.id]} and {s.origin}")
        ids[s.id] = s.origin
    _no_shared_files(stelas)

    for s in list(stelas):
        s.labels = _labels_for(s, labelers, deps) if s.source != "workspace" else []
        blocked = [lab for lab in s.labels if lab[0] in ws_stela.labels_block]
        if blocked:
            value, by, note = blocked[0]
            reason = f"labeled {value} by {by}" + (f": {note}" if note else "")
            warnings.append(f"{s.id}: {reason}; its guidance is left out (security.block)")
            stelas.remove(s)
            skipped.append((s, reason))
    stelas.sort(key=lambda s: (s.rank, s.id, s.order))  # equal precedence: by stela id (SPEC §7.6)
    for s in stelas:   # a check that cannot run should say so once, with the line that lets it (SPEC §10.1)
        tools = dict.fromkeys(g.tool for g in s.guides if g.kind == "check" and s.source != "workspace"
                              and g.tool not in s.allow and not s.checks_off)
        warnings += [f"{s.id} has checks that run {tool}, but its [[use]] entry does not let them run, so "
                     f"they are skipped. {allow_line(s, tool)}. To skip them on purpose, write checks = {{}}" for tool in tools]
    return Workspace(root, ws_stela, stelas, deps, warnings, skipped, labelers)


def _no_shared_files(stelas: list[Stela]) -> None:
    """Different stelas must never write the same delivered file (SPEC §9): `pkg:npm/acme-ui-kit` and
    `pkg:npm/@acme/ui-kit` would share `.stela/pkg-npm-acme-ui-kit/`, and the later would replace the other."""
    seen: dict[str, str] = {}
    for s in stelas:   # lower case: macOS and Windows file systems ignore case
        names = [f".stela/{slug(s.id).lower()}/"] if s.source != "workspace" else []
        names += [f"stela-{slug(i.ref).lower()}.*" for i in s.guides]
        for name in names:
            if seen.get(name, s.id) != s.id:
                raise StelaError(f"{seen[name]} and {s.id} would write the same files ({name}); "
                                 "a resolver cannot deliver both")
            seen[name] = s.id


# ------------------------------------------------------------------ labels (SPEC §10.4)

@dataclass
class Labeler:
    name: str          # the id of the stela that declares the labels
    labels: list[dict]


def _labels_for(s: Stela, labelers: list[Labeler], deps: dict[str, Dep]) -> list[tuple[str, str, str]]:
    """Labels that apply to `s`. `versions` is matched against the installed version of a package, and against the
    tag a repository is used at."""
    package = deps.get(s.id) if s.source == "package" else None
    version = package.version if package else (s.version or "0")
    out, digest = [], None
    for labeler in labelers:
        for lab in labeler.labels:
            if lab["about"] != s.id or not vers_contains(lab.get("versions", "*"), version):
                continue
            if lab.get("digest"):
                digest = digest or stela_digest(s)
                if lab["digest"] != digest:
                    continue
            out.append((lab["value"], labeler.name, lab.get("note", "")))
    return out


# ------------------------------------------------------------------ selection

def _package_of(s: Stela) -> str | None:
    return s.id if s.source == "package" else None


def evaluate(ins: Guide, ws: Workspace, facts: Facts | None) -> Decision:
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
    if ins.hidden and s.source != "workspace":
        return excluded(f"{ins.hidden}, which agents read and reviewers do not see")

    pkg = _package_of(s)
    if pkg:
        why.append(f"{label(pkg, ws.deps[pkg])} is installed")
    why += [f"labeled {value} by {by}" for value, by, _ in s.labels]

    if w.deps:   # the workspace has one of them installed, in range
        found = [(sel, ws.deps[sel.purl]) for sel in w.deps
                 if sel.purl in ws.deps and vers_contains(sel.versions, ws.deps[sel.purl].version)]
        if not found:
            return excluded("; ".join(_miss(sel, ws) for sel in w.deps))
        why.append(label(found[0][0].purl, found[0][1]))

    if w.imports:   # the target file imports one of them, installed in range
        installed = [sel for sel in w.imports
                     if sel.purl in ws.deps and vers_contains(sel.versions, ws.deps[sel.purl].version)]
        if not installed:
            return excluded("; ".join(_miss(sel, ws) for sel in w.imports))
        if static:
            conditions.append("working on a file that imports " + " or ".join(short_name(x.purl) for x in installed))
        else:
            hit = next((sel for sel in installed if sel.purl in facts.imports), None)
            if not hit:
                names = " or ".join(short_name(x.purl) for x in installed)
                return excluded(f"target does not import {names}" if facts.path else "needs a target file")
            why.append("imports " + label(hit.purl, ws.deps[hit.purl]))

    if w.paths:
        if static:
            globs = [g.lstrip("/") for g in w.paths]
        elif not facts.path or not any(glob_match(g, facts.path) for g in w.paths):
            return excluded(f"path does not match {', '.join(w.paths)}" if facts.path else "needs a target file")
        else:
            why.append("path matches " + next(g for g in w.paths if glob_match(g, facts.path)))

    if w.tasks:
        if static:
            conditions.append("the task is " + " or ".join(w.tasks))
        elif facts.task not in w.tasks:
            return excluded(f"only for task {' or '.join(w.tasks)}")
        else:
            why.append(f"task is {facts.task}")

    if static:
        if conditions:
            return Decision(ins, "conditional", "", globs, " and ".join(conditions))
        if globs:
            return Decision(ins, "scoped", "", globs)
        return Decision(ins, "global", "; ".join(why) or "applies everywhere")
    return Decision(ins, "active", "; ".join(why) or "applies everywhere")


def _miss(sel, ws: Workspace) -> str:
    dep = ws.deps.get(sel.purl)
    if not dep:
        return f"{short_name(sel.purl)} is not installed"
    return f"{short_name(sel.purl)} {dep.version} is outside {sel.versions}"


def resolve(ws: Workspace, facts: Facts | None = None) -> Resolution:
    decisions = [evaluate(i, ws, facts) for s in ws.stelas for i in s.guides]
    reported = {d.ins.ref for d in decisions}
    for s, reason in ws.skipped:   # each ref once
        for i in s.guides:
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
                errors.append(f"{d.ins.ref} cannot override {ref}: a guide can only override one declared "
                              "before it (SPEC §3.8)")
            elif target.ins.locked:
                errors.append(f"{d.ins.ref} cannot override {ref}: it is locked")
            elif target.status != "excluded":
                target.status, target.reason = "excluded", f"overridden by {d.ins.ref}"
    decisions.sort(key=lambda d: (d.ins.stela.rank, d.ins.stela.id, d.ins.stela.order, d.ins.index))  # SPEC §7.6
    return Resolution(decisions, errors, warnings)


# ------------------------------------------------------------------ lock (SPEC §8)

def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stela_digest(s: Stela) -> str:
    files: dict[str, str] = {}
    for ins in s.guides:
        p = s.root / ins.path
        for f in ([x for x in p.rglob("*") if x.is_file()] if p.is_dir() else [p] if p.is_file() else []):
            files[f.relative_to(s.root).as_posix()] = _sha(f.read_bytes())
    lines = [f"stela.toml {_sha(s.manifest_path.read_bytes())}"]
    lines += [f"{k} {v}" for k, v in sorted(files.items())]
    return "sha256:" + _sha("\n".join(lines).encode())


def render_lock(ws: Workspace) -> str:
    """stela.lock: one [[source]] per stela read, in the order of precedence (SPEC §8)."""
    out = ["# Generated by stela. Do not edit.", f"lock-version = {LOCK_VERSION}"]
    for s in sorted(ws.stelas, key=lambda s: (s.rank, s.id)):
        out += ["", "[[source]]", f"id = {json.dumps(s.id)}"]
        if s.via:
            out.append(f"from = {json.dumps(s.via)}")
        if s.source == "package":
            out.append(f"version = {json.dumps(s.version)}")
        if s.commit:
            out.append(f"commit = {json.dumps(s.commit)}")
        out += [f"digest = {json.dumps(stela_digest(s))}",
                "guides = [" + ", ".join(json.dumps(i.id) for i in s.guides) + "]"]
    return "\n".join(out) + "\n"


def lock_entries(text: str) -> dict[str, dict] | None:
    """id -> entry of a stela.lock; None when it cannot be read, {} for a lock of an older lock-version."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None
    if data.get("lock-version", LOCK_VERSION) != LOCK_VERSION:
        return {}
    return {e.get("id", "?"): e for e in data.get("source", []) if isinstance(e, dict)}


def _is_package(e: dict) -> bool:
    return "version" in e


def lock_changes(old: str | None, new: str, deps: dict[str, Dep] | None = None) -> list[str]:
    """How the committed stela.lock (`old`) differs from what resolution produces now (`new`), one line each."""
    if old is None:
        return ["there is no stela.lock yet"]
    before, after = lock_entries(old), lock_entries(new)
    if before is None:
        return ["stela.lock cannot be parsed"]
    if not before and "lock-version = 1" in old:
        return ["stela.lock was written for spec 0.1 (lock-version 1); `stela sync` rewrites it"]
    named = lambda e: f"{e.get('id')}" + (f" {e['version']}" if e.get("version") else "")
    out = []
    for sid, e in before.items():
        if sid in after:
            continue
        if _is_package(e) and deps is not None and sid not in deps:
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
        elif b.get("from") != e.get("from"):
            same = b.get("commit") and b.get("commit") == e.get("commit")
            out.append(f"{sid}: from {b.get('from')} in stela.lock, {e.get('from')} now"
                       + (" (the same commit)" if same else ""))
        elif b.get("commit") != e.get("commit"):
            out.append(f"{sid}: commit {str(b.get('commit'))[:12]} in stela.lock, {str(e.get('commit'))[:12]} now")
        elif b.get("digest") != e.get("digest"):
            out.append(f"{sid}: " + ("its stela.toml or the files it lists changed" if not e.get("from")
                                     else "its content changed under the same version" if _is_package(e)
                                     else "its content changed"))
    if not out and old != new:
        out.append("stela.lock differs in order only")
    return out
