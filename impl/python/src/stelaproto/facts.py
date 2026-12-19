"""Fact extraction (SPEC §6, Appendices B and C). This is the only ecosystem-specific part of the resolver."""

from __future__ import annotations

import json
import os
import re
import tomllib
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlparse

from .core import StelaError, langs_for, split_purl

MAX_SCAN_BYTES = 512 * 1024


@dataclass
class Dep:
    purl: str
    version: str
    origin: str
    ecosystem: str
    location: Path | None = None  # installed package directory or archive, when known
    modules: list[str] = field(default_factory=list)  # import names, when they differ from the package name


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
    """package-lock.json, when packages are not installed: installed packages say what is really there."""
    text = None if (root / "node_modules").is_dir() else _read(root / "package-lock.json")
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


def _pub_lock(root: Path):
    """`pubspec.lock` (Dart and Flutter). Installed locations come from .dart_tool/package_config.json."""
    text = _read(root / "pubspec.lock")
    if not text:
        return
    where = _pub_locations(root)
    name, version, inside = None, None, False
    for line in text.splitlines() + ["end:"]:
        if not line.startswith(" "):
            if name and version:
                yield Dep(f"pkg:pub/{name}", version, "pubspec.lock", "pub", where.get(name))
            name, version, inside = None, None, line.strip() == "packages:"
            continue
        if not inside:
            continue
        m = re.match(r"^  ([a-z0-9_]+):\s*$", line)
        if m:
            if name and version:
                yield Dep(f"pkg:pub/{name}", version, "pubspec.lock", "pub", where.get(name))
            name, version = m.group(1), None
        m = re.match(r"""^    version:\s*["']?([^"'\s]+)""", line)
        if m and name:
            version = m.group(1)


def _pub_locations(root: Path) -> dict[str, Path]:
    config = root / ".dart_tool" / "package_config.json"
    try:
        packages = json.loads(_read(config) or "{}").get("packages") or []
    except json.JSONDecodeError:
        return {}
    out = {}
    for p in packages:
        uri = str(p.get("rootUri") or "")
        if uri.startswith("file://"):
            out[p.get("name")] = Path(unquote(urlparse(uri).path))
        elif uri:
            out[p.get("name")] = (config.parent / uri).resolve()
    return out


def _pep503(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _site_packages(root: Path) -> list[Path]:
    """site-packages of the workspace's virtual environment: .venv/ or venv/, else $VIRTUAL_ENV."""
    envs = [root / ".venv", root / "venv"]
    envs = [e for e in envs if e.is_dir()] or ([Path(os.environ["VIRTUAL_ENV"])] if os.environ.get("VIRTUAL_ENV") else [])
    for env in envs:
        found = sorted(env.glob("lib/python3*/site-packages")) + sorted(env.glob("Lib/site-packages"))
        if found:
            return found
    return []


def _record(dist_info: Path) -> list[str]:
    """Paths listed in a wheel's RECORD, relative to site-packages."""
    return [line.split(",", 1)[0] for line in (_read(dist_info / "RECORD") or "").splitlines() if line]


def _python_installed(root: Path):
    for sp in _site_packages(root):
        for dist in sorted(sp.glob("*.dist-info")):
            head = (_read(dist / "METADATA") or "").split("\n\n", 1)[0]
            fields = dict(re.findall(r"^(Name|Version):[ \t]*(.+?)[ \t]*$", head, re.M))
            if not fields.get("Name") or not fields.get("Version"):
                continue
            tops = (_read(dist / "top_level.txt") or "").split()
            tops = tops or sorted({p.split("/", 1)[0].removesuffix(".py") for p in _record(dist)
                                   if not p.startswith(("..", "/")) and ".dist-info" not in p.split("/", 1)[0]
                                   and not p.startswith("__pycache__") and (p.endswith(".py") or "/" in p)})
            origin = dist.relative_to(root).as_posix() if dist.is_relative_to(root) else str(dist)
            yield Dep(f"pkg:pypi/{_pep503(fields['Name'])}", fields["Version"], origin, "pypi", dist, tops)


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


# ------------------------------------------------------------------ CycloneDX SBOM (any ecosystem)

SBOM_DEFAULTS = ("bom.json", "sbom.json", "*.cdx.json", "target/bom.json",
                 "build/reports/bom.json", "build/reports/cyclonedx/bom.json")


def _sbom(root: Path, patterns: list[str] | None = None):
    """Components of CycloneDX JSON SBOMs, which build plugins generate with exact versions and purls."""
    seen: set[Path] = set()
    for pattern in patterns if patterns is not None else SBOM_DEFAULTS:
        try:
            paths = sorted(root.glob(pattern))
        except (ValueError, NotImplementedError):
            continue
        for path in paths:
            path = path.resolve()
            if path in seen or not path.is_file() or not path.is_relative_to(root):
                continue
            seen.add(path)
            try:
                data = json.loads(_read(path) or "null")
            except json.JSONDecodeError:
                continue
            if not isinstance(data, dict) or data.get("bomFormat") != "CycloneDX":
                continue
            origin = path.relative_to(root).as_posix()
            stack = list(data.get("components") or [])
            while stack:
                c = stack.pop(0)
                if not isinstance(c, dict):
                    continue
                stack.extend(c.get("components") or [])
                try:
                    purl, version = split_purl(c.get("purl"))
                except StelaError:
                    continue
                yield Dep(purl, version or str(c.get("version") or ""), origin, purl[4:].split("/", 1)[0])


EXTRACTORS = (_npm_node_modules, _npm_lock, _gradle_lock, _cargo_lock, _go_mod, _conan_lock, _pub_lock,
              _python_installed, _python_locks, _sbom)


def workspace_deps(root: Path, sbom: list[str] | None = None) -> dict[str, Dep]:
    """Map of purl -> Dep. Earlier sources win: installed packages, then lock files, then SBOMs."""
    root = Path(root).resolve()
    deps: dict[str, Dep] = {}
    for extract in EXTRACTORS:
        for dep in (extract(root, sbom) if extract is _sbom else extract(root)) or ():
            if dep.version:
                deps.setdefault(dep.purl, dep)
    return deps


def _declares_npm_deps(root: Path) -> bool:
    try:
        data = json.loads(_read(root / "package.json") or "{}")
    except json.JSONDecodeError:
        return False
    return isinstance(data, dict) and any(data.get(k) for k in ("dependencies", "devDependencies"))


def dependency_warnings(root: Path, deps: dict[str, Dep]) -> list[str]:
    """Build files that are present but yielded no dependency facts: guidance that needs them is left out."""
    have = {d.ecosystem for d in deps.values()}
    checks = [
        ("package.json", "npm", _declares_npm_deps(root),
         "there is no node_modules/ or package-lock.json (install dependencies first)"),
        ("pom.xml", "maven", (root / "pom.xml").is_file(),
         "there is no CycloneDX SBOM (target/bom.json) to read Maven dependencies from"),
        ("build.gradle", "maven", any((root / n).is_file() for n in ("build.gradle", "build.gradle.kts")),
         "there is no gradle.lockfile or CycloneDX SBOM to read Gradle dependencies from"),
        ("Cargo.toml", "cargo", (root / "Cargo.toml").is_file(), "there is no Cargo.lock"),
        ("pyproject.toml", "pypi", (root / "pyproject.toml").is_file(),
         "there is no virtual environment (.venv/), uv.lock, poetry.lock or pinned requirements.txt"),
        ("conanfile", "conan", any((root / n).is_file() for n in ("conanfile.txt", "conanfile.py")), "there is no conan.lock"),
        ("pubspec.yaml", "pub", (root / "pubspec.yaml").is_file(), "there is no pubspec.lock (run `dart pub get`)"),
    ]
    return [f"{name} is here, but {why}. Guidance that depends on {eco} packages is left out."
            for name, eco, present, why in checks if present and eco not in have]


# ------------------------------------------------------------------ dependency stelas (Appendix B)

def _maven_jar(group: str, artifact: str, version: str) -> Path | None:
    repos = [Path(p) for p in os.environ.get("STELA_MAVEN_REPO", "").split(os.pathsep) if p]
    repos.append(Path.home() / ".m2" / "repository")
    for repo in repos:
        jar = repo / group.replace(".", "/") / artifact / version / f"{artifact}-{version}.jar"
        if jar.is_file():
            return jar
    cache = Path.home() / ".gradle" / "caches" / "modules-2" / "files-2.1" / group / artifact / version
    return next(iter(sorted(cache.glob(f"*/{artifact}-{version}.jar"))), None) if cache.is_dir() else None


def _cargo_dir(root: Path, name: str, version: str) -> Path | None:
    """A crate's sources: `cargo vendor` output, else the registry cache in $CARGO_HOME (default ~/.cargo)."""
    for d in (root / "vendor" / name, root / "vendor" / f"{name}-{version}"):
        if (d / "Cargo.toml").is_file():
            return d
    home = Path(os.environ.get("CARGO_HOME") or Path.home() / ".cargo")
    return next(iter(sorted((home / "registry" / "src").glob(f"*/{name}-{version}"))), None)


def _go_dir(root: Path, module: str, version: str) -> Path | None:
    """A module's sources: `go mod vendor` output, else the module cache ($GOMODCACHE, default ~/go/pkg/mod)."""
    if (root / "vendor" / module).is_dir():
        return root / "vendor" / module
    cache = os.environ.get("GOMODCACHE") or Path(os.environ.get("GOPATH") or Path.home() / "go") / "pkg" / "mod"
    escaped = re.sub(r"[A-Z]", lambda m: "!" + m.group(0).lower(), module)  # the cache's case encoding
    d = Path(cache) / f"{escaped}@{version}"
    return d if d.is_dir() else None


def _pypi_dir(root: Path, dep: Dep) -> Path | None:
    """The import package in which a wheel ships its stela: `<package>/stela.toml`, listed in RECORD."""
    dist = dep.location if dep.location and dep.location.name.endswith(".dist-info") else None
    if dist is None:
        name = _pep503(dep.purl.split("/", 1)[1])
        dist = next((d for sp in _site_packages(root) for d in sorted(sp.glob("*.dist-info"))
                     if _pep503(d.name[:-len(".dist-info")].rsplit("-", 1)[0]) == name
                     and d.name[:-len(".dist-info")].rsplit("-", 1)[-1] == dep.version), None)
    if dist is None:
        return None
    hit = next((p for p in _record(dist) if re.fullmatch(r"[A-Za-z_][\w]*/stela\.toml", p)), None)
    return (dist.parent / hit).parent if hit else None


def dependency_stela_dir(root: Path, dep: Dep) -> Path | None:
    """Directory holding the stela a package ships, extracting it from an archive when needed."""
    if dep.ecosystem == "pypi" and dep.version:
        return _pypi_dir(root, dep)
    if dep.ecosystem in ("cargo", "golang") and not dep.location and dep.version:
        name = dep.purl.split("/", 1)[1]
        dep.location = (_cargo_dir if dep.ecosystem == "cargo" else _go_dir)(root, name, dep.version)
    if dep.ecosystem in ("npm", "cargo", "golang", "conan", "pub"):
        if dep.location and (dep.location / "stela.toml").is_file():
            return dep.location
        return None
    if dep.ecosystem == "maven" and dep.version:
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
DART_RE = re.compile(r"""^\s*(?:import|export)\s+["']package:([a-z0-9_]+)/""", re.M)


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
        by_module = {m: purl for purl, d in deps.items() if d.ecosystem == "pypi" for m in d.modules}
        for mod in PY_RE.findall(text):
            purl = by_module.get(mod) or f"pkg:pypi/{_pep503(mod)}"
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
    if "dart" in langs:
        for name in DART_RE.findall(text):
            if f"pkg:pub/{name}" in deps:
                found.add(f"pkg:pub/{name}")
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
