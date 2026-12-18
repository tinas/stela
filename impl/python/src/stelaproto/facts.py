"""Fact extraction (SPEC §4, Appendix C). This is the only ecosystem-specific part of the resolver."""

from __future__ import annotations

import json
import os
import re
import tomllib
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .core import langs_for

MAX_SCAN_BYTES = 512 * 1024


@dataclass
class Dep:
    purl: str
    version: str
    origin: str
    ecosystem: str
    location: Path | None = None  # installed package directory or archive, when known


@dataclass
class Facts:
    root: Path
    deps: dict[str, Dep]
    path: str | None = None
    langs: set[str] = field(default_factory=set)
    imports: set[str] = field(default_factory=set)
    task: str | None = None


# ------------------------------------------------------------------ deps

def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _npm_node_modules(root: Path):
    nm = root / "node_modules"
    if not nm.is_dir():
        return
    for entry in sorted(nm.iterdir()):
        if entry.name.startswith("."):
            continue
        pkgs = sorted(entry.iterdir()) if entry.name.startswith("@") and entry.is_dir() else [entry]
        for pkg in pkgs:
            text = _read(pkg / "package.json")
            if not text:
                continue
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict) and data.get("name") and data.get("version"):
                yield Dep(f"pkg:npm/{data['name']}", str(data["version"]),
                          (pkg / "package.json").relative_to(root).as_posix(), "npm", pkg)


def _npm_lock(root: Path):
    text = _read(root / "package-lock.json")
    if not text:
        return
    for key, meta in (json.loads(text).get("packages") or {}).items():
        if key.startswith("node_modules/") and key.count("node_modules/") == 1 and meta.get("version"):
            yield Dep(f"pkg:npm/{key[len('node_modules/'):]}", meta["version"], "package-lock.json", "npm",
                      root / key)


def _gradle_lock(root: Path):
    text = _read(root / "gradle.lockfile")
    if not text:
        return
    for line in text.splitlines():
        coord = line.strip().split("=", 1)[0]
        parts = coord.split(":")
        if line.startswith("#") or len(parts) < 3:
            continue
        yield Dep(f"pkg:maven/{parts[0]}/{parts[1]}", parts[2], "gradle.lockfile", "maven")


def _cargo_lock(root: Path):
    text = _read(root / "Cargo.lock")
    if not text:
        return
    for pkg in tomllib.loads(text).get("package", []):
        yield Dep(f"pkg:cargo/{pkg['name']}", pkg["version"], "Cargo.lock", "cargo")


def _go_mod(root: Path):
    text = _read(root / "go.mod")
    if not text:
        return
    block = False
    for line in text.splitlines():
        line = line.split("//", 1)[0].strip()
        if line.startswith("require ("):
            block = True
            continue
        if block and line == ")":
            block = False
            continue
        parts = line.split()
        if parts[:1] == ["require"] and len(parts) >= 3:
            parts = parts[1:]
        elif not block or len(parts) < 2:
            continue
        yield Dep(f"pkg:golang/{parts[0]}", parts[1], "go.mod", "golang")


def _conan_lock(root: Path):
    text = _read(root / "conan.lock")
    if not text:
        return
    for ref in json.loads(text).get("requires", []):
        name, _, rest = ref.partition("/")
        version = re.split(r"[@#%]", rest, maxsplit=1)[0]
        if name and version:
            yield Dep(f"pkg:conan/{name}", version, "conan.lock", "conan")


def _pep503(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _python_locks(root: Path):
    for fname in ("uv.lock", "poetry.lock"):
        text = _read(root / fname)
        if text:
            for pkg in tomllib.loads(text).get("package", []):
                if pkg.get("name") and pkg.get("version"):
                    yield Dep(f"pkg:pypi/{_pep503(pkg['name'])}", pkg["version"], fname, "pypi")
    text = _read(root / "requirements.txt")
    if text:
        for line in text.splitlines():
            m = re.match(r"^\s*([A-Za-z0-9_.\-]+)\s*==\s*([^\s;#]+)", line)
            if m:
                yield Dep(f"pkg:pypi/{_pep503(m.group(1))}", m.group(2), "requirements.txt", "pypi")


EXTRACTORS = (_npm_node_modules, _npm_lock, _gradle_lock, _cargo_lock, _go_mod, _conan_lock, _python_locks)


def workspace_deps(root: Path) -> dict[str, Dep]:
    """Map of purl -> Dep. Earlier extractors win (installed node_modules before package-lock.json)."""
    deps: dict[str, Dep] = {}
    for extract in EXTRACTORS:
        for dep in extract(root) or ():
            deps.setdefault(dep.purl, dep)
    return deps


# ------------------------------------------------------------------ dependency stelae (Appendix B)

def _maven_jar(group: str, artifact: str, version: str) -> Path | None:
    repos = [Path(p) for p in os.environ.get("STELA_MAVEN_REPO", "").split(os.pathsep) if p]
    repos.append(Path.home() / ".m2" / "repository")
    for repo in repos:
        jar = repo / group.replace(".", "/") / artifact / version / f"{artifact}-{version}.jar"
        if jar.is_file():
            return jar
    cache = Path.home() / ".gradle" / "caches" / "modules-2" / "files-2.1" / group / artifact / version
    return next(iter(sorted(cache.glob(f"*/{artifact}-{version}.jar"))), None) if cache.is_dir() else None


def dependency_stela_dir(root: Path, dep: Dep) -> Path | None:
    """Directory holding the stela a package ships, extracting it from an archive when needed."""
    if dep.ecosystem in ("npm", "cargo", "golang", "conan"):
        if dep.location and (dep.location / "stela.toml").is_file():
            return dep.location
        return None
    if dep.ecosystem == "maven":
        group, artifact = dep.purl[len("pkg:maven/"):].split("/", 1)
        jar = _maven_jar(group, artifact, dep.version)
        if not jar:
            return None
        with zipfile.ZipFile(jar) as zf:
            members = [m for m in zf.namelist() if m.startswith("META-INF/stela/") and not m.endswith("/")]
            if "META-INF/stela/stela.toml" not in members:
                return None
            out = root / ".stela" / "cache" / "maven" / group / artifact / dep.version
            for m in members:
                target = (out / m[len("META-INF/stela/"):]).resolve()
                if not target.is_relative_to(out.resolve()):
                    continue  # zip-slip guard
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(m))
        dep.location = jar
        return out
    return None


# ------------------------------------------------------------------ imports (heuristic, Appendix C)

JS_RE = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)['"]([^'"\n]+)['"]""")
JVM_RE = re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+)", re.M)
PY_RE = re.compile(r"^\s*(?:from|import)\s+([A-Za-z_][\w]*)", re.M)
RUST_RE = re.compile(r"\b(?:use|extern\s+crate)\s+([A-Za-z_]\w*)")
GO_RE = re.compile(r'"([^"\s]+)"')
INCLUDE_RE = re.compile(r'^\s*#\s*include\s*[<"]([A-Za-z0-9_.+\-]+)/', re.M)


def _js_package(spec: str) -> str | None:
    if spec.startswith((".", "/", "node:", "#")):
        return None
    parts = spec.split("/")
    if spec.startswith("@"):
        return "/".join(parts[:2]) if len(parts) >= 2 and len(parts[0]) > 1 and parts[1] else None
    return parts[0] or None


def target_imports(root: Path, rel: str, deps: dict[str, Dep]) -> set[str]:
    path = root / rel
    try:
        text = path.read_bytes()[:MAX_SCAN_BYTES].decode("utf-8", "replace")
    except OSError:
        return set()
    langs, found = langs_for(rel), set()
    if langs & {"js", "ts", "vue", "svelte"}:
        for spec in JS_RE.findall(text):
            name = _js_package(spec)
            if name and f"pkg:npm/{name}" in deps:
                found.add(f"pkg:npm/{name}")
    if langs & {"java", "kotlin", "scala"}:
        groups: dict[str, list[str]] = {}
        for purl in deps:
            if purl.startswith("pkg:maven/"):
                groups.setdefault(purl[len("pkg:maven/"):].split("/")[0], []).append(purl)
        for imp in JVM_RE.findall(text):
            best = max((g for g in groups if imp == g or imp.startswith(g + ".")), key=len, default=None)
            if best:
                found.update(groups[best])
    if "python" in langs:
        for mod in PY_RE.findall(text):
            purl = f"pkg:pypi/{_pep503(mod)}"
            if purl in deps:
                found.add(purl)
    if "rust" in langs:
        for crate in RUST_RE.findall(text):
            for purl in (f"pkg:cargo/{crate}", f"pkg:cargo/{crate.replace('_', '-')}"):
                if purl in deps:
                    found.add(purl)
    if "go" in langs:
        mods = [p for p in deps if p.startswith("pkg:golang/")]
        for imp in GO_RE.findall(text):
            for purl in mods:
                mod = purl[len("pkg:golang/"):]
                if imp == mod or imp.startswith(mod + "/"):
                    found.add(purl)
    if langs & {"c", "cpp"}:
        for name in INCLUDE_RE.findall(text):
            if f"pkg:conan/{name}" in deps:
                found.add(f"pkg:conan/{name}")
    return found


def target_facts(root: Path, deps: dict[str, Dep], path: str | None, task: str | None) -> Facts:
    rel = None
    if path:
        p = Path(path)
        if not p.is_absolute():
            p = Path.cwd() / p if (Path.cwd() / p).exists() else root / p
        p = p.resolve()
        try:
            rel = p.relative_to(root.resolve()).as_posix()
        except ValueError:
            rel = Path(path).as_posix()
    return Facts(root=root, deps=deps, path=rel, langs=langs_for(rel) if rel else set(),
                 imports=target_imports(root, rel, deps) if rel else set(), task=task)
