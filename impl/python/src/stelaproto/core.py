"""Core model of the Stela protocol: purl, vers, globs, languages and manifests (SPEC §3-§5)."""

from __future__ import annotations

import functools
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

SPEC_VERSIONS = {"0.1"}
CORE_KINDS = {"instructions", "skill", "check", "eval"}
TASKS = {"feature", "fix", "refactor", "test", "review", "upgrade", "docs"}
SOURCES = ("overlay", "dependency", "use", "workspace")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
TOP_KEYS = {"stela", "use", "overlay", "checks", "render", "inscription"}
INSCRIPTION_KEYS = {"id", "kind", "path", "summary", "load", "tokens", "locked",
                    "overrides", "when", "tool", "args", "covers"}
WHEN_KEYS = {"paths", "langs", "tasks", "deps", "imported"}
RENDER_TARGETS = ("agents-md", "claude", "copilot", "cursor")


class StelaError(Exception):
    """A manifest or resolution error the user has to fix."""


# ------------------------------------------------------------------ purl

def split_purl(value: str) -> tuple[str, str | None]:
    """Split a purl into (normalized base without version, version or None)."""
    if not isinstance(value, str) or not value.startswith("pkg:"):
        raise StelaError(f"not a purl: {value!r}")
    rest = value[4:].split("#", 1)[0].split("?", 1)[0]
    type_, _, path = rest.partition("/")
    path = unquote(path).strip("/")
    if not type_ or not path:
        raise StelaError(f"not a purl: {value!r}")
    head, _, last = path.rpartition("/")
    name, _, version = last.partition("@")
    if not name:
        raise StelaError(f"not a purl: {value!r}")
    base = f"pkg:{type_.lower()}/{head + '/' if head else ''}{name}"
    return base, (version or None)


def normalize_purl(value: str) -> str:
    return split_purl(value)[0]


def short_name(purl: str) -> str:
    """pkg:npm/@tanstack/vue-query -> @tanstack/vue-query"""
    return purl.split("/", 1)[1] if "/" in purl else purl


def split_ref(ref: str) -> tuple[str, str]:
    base, sep, ins_id = ref.partition("#")
    if not sep or not ID_RE.match(ins_id):
        raise StelaError(f"not an inscription ref (expected <purl>#<id>): {ref!r}")
    return normalize_purl(base), ins_id


# ------------------------------------------------------------------ versions (vers, SPEC §5.3)

_VER_RE = re.compile(r"^[vV]?(\d+(?:\.\d+)*)(.*)$")
_CMP_RE = re.compile(r"^(>=|<=|!=|=|<|>)?\s*(.+)$")


def _tokens(s: str) -> list[int | str]:
    return [int(t) if t.isdigit() else t.lower() for t in re.findall(r"\d+|[A-Za-z]+", s)]


def compare_versions(a: str, b: str) -> int:
    """Semver-like comparison: numeric release first, then pre-release (lower than release)."""
    def key(v: str):
        v = v.strip().split("+", 1)[0]
        m = _VER_RE.match(v)
        if not m:
            return (), v
        return tuple(int(x) for x in m.group(1).split(".")), m.group(2).lstrip("-.")

    (na, ra), (nb, rb) = key(a), key(b)
    width = max(len(na), len(nb))
    na, nb = na + (0,) * (width - len(na)), nb + (0,) * (width - len(nb))
    if na != nb:
        return -1 if na < nb else 1
    if ra == rb:
        return 0
    if not ra:
        return 1
    if not rb:
        return -1
    for x, y in zip(_tokens(ra), _tokens(rb)):
        if x == y:
            continue
        if isinstance(x, int) and isinstance(y, int):
            return -1 if x < y else 1
        if isinstance(x, int):
            return -1
        if isinstance(y, int):
            return 1
        return -1 if x < y else 1
    return (len(_tokens(ra)) > len(_tokens(rb))) - (len(_tokens(ra)) < len(_tokens(rb)))


def parse_vers(spec: str) -> list[tuple[str, str]]:
    spec = (spec or "*").strip()
    if spec.startswith("vers:"):
        spec = spec.split("/", 1)[1] if "/" in spec else "*"
    if spec == "*":
        return [("*", "")]
    out = []
    for part in spec.split("|"):
        part = part.strip()
        if part == "*":
            return [("*", "")]
        m = _CMP_RE.match(part)
        if not m or not m.group(2).strip():
            raise StelaError(f"invalid version constraint: {spec!r}")
        out.append((m.group(1) or "=", m.group(2).strip()))
    return out


def vers_contains(spec: str, version: str) -> bool:
    """Containment per the vers algorithm (purl-spec VERSION-RANGE-SPEC)."""
    constraints = parse_vers(spec)
    if constraints[0][0] == "*":
        return True
    for op, v in constraints:
        if op == "=" and compare_versions(version, v) == 0:
            return True
        if op == "!=" and compare_versions(version, v) == 0:
            return False
    ranges = sorted(((op, v) for op, v in constraints if op not in ("=", "!=")),
                    key=functools.cmp_to_key(lambda x, y: compare_versions(x[1], y[1])))
    if not ranges:
        return any(op == "!=" for op, _ in constraints)

    def sat(op: str, v: str) -> bool:
        c = compare_versions(version, v)
        return {"<": c < 0, "<=": c <= 0, ">": c > 0, ">=": c >= 0}[op]

    last = len(ranges) - 1
    for i, (op, v) in enumerate(ranges):
        if i == 0 and op in ("<", "<=") and sat(op, v):
            return True
        if i == last and op in (">", ">=") and sat(op, v):
            return True
        if i < last:
            nop, nv = ranges[i + 1]
            if op in (">", ">=") and nop in ("<", "<=") and sat(op, v) and sat(nop, nv):
                return True
    return False


# ------------------------------------------------------------------ globs (SPEC §5.4)

def _translate(g: str) -> str:
    out, i = [], 0
    while i < len(g):
        if g.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif g.startswith("**", i):
            out.append(".*")
            i += 2
        elif g[i] == "*":
            out.append("[^/]*")
            i += 1
        elif g[i] == "?":
            out.append("[^/]")
            i += 1
        elif g[i] == "{" and "}" in g[i:]:
            j = g.index("}", i)
            out.append("(?:" + "|".join(_translate(alt) for alt in g[i + 1:j].split(",")) + ")")
            i = j + 1
        else:
            out.append(re.escape(g[i]))
            i += 1
    return "".join(out)


@functools.lru_cache(maxsize=1024)
def glob_regex(glob: str) -> re.Pattern[str]:
    g = glob.strip()
    if g.startswith("./"):
        g = g[2:]
    g = g.lstrip("/")
    if g.endswith("/"):
        g += "**"
    if "/" not in g:
        g = "**/" + g
    return re.compile("^" + _translate(g) + "$")


def glob_match(glob: str, path: str) -> bool:
    return bool(glob_regex(glob).match(path))


# ------------------------------------------------------------------ languages (Appendix A)

LANG_EXTS: dict[str, list[str]] = {
    "c": [".c", ".h"], "cpp": [".cc", ".cpp", ".cxx", ".hh", ".hpp", ".hxx"], "csharp": [".cs"],
    "css": [".css", ".scss", ".sass", ".less"], "go": [".go"], "html": [".html", ".htm"],
    "java": [".java"], "js": [".js", ".mjs", ".cjs", ".jsx"], "kotlin": [".kt", ".kts"],
    "markdown": [".md", ".mdx"], "php": [".php"], "python": [".py", ".pyi"], "ruby": [".rb"],
    "rust": [".rs"], "scala": [".scala"], "sql": [".sql"], "swift": [".swift"],
    "ts": [".ts", ".mts", ".cts", ".tsx"], "vue": [".vue"], "svelte": [".svelte"],
    "yaml": [".yml", ".yaml"],
}
EXT_LANG = {ext: lang for lang, exts in LANG_EXTS.items() for ext in exts}


def langs_for(path: str) -> set[str]:
    ext = PurePosixPath(path).suffix.lower()
    langs = {EXT_LANG[ext]} if ext in EXT_LANG else set()
    if ext in (".vue", ".svelte"):
        langs.add("ts")
    return langs


def lang_globs(langs: list[str]) -> list[str]:
    return [f"**/*{ext}" for lang in langs for ext in LANG_EXTS.get(lang, [])]


# ------------------------------------------------------------------ manifest model (SPEC §3)

@dataclass
class DepSelector:
    purl: str
    versions: str = "*"
    scope: str = "workspace"


@dataclass
class When:
    paths: list[str] = field(default_factory=list)
    langs: list[str] = field(default_factory=list)
    tasks: list[str] = field(default_factory=list)
    deps: list[DepSelector] = field(default_factory=list)
    imported: bool = False


@dataclass
class Inscription:
    id: str
    kind: str
    path: str
    summary: str = ""
    load: str = "on-demand"
    tokens: int | None = None
    locked: bool = False
    overrides: list[str] = field(default_factory=list)
    when: When = field(default_factory=When)
    tool: str | None = None
    args: list[str] = field(default_factory=list)
    covers: list[str] = field(default_factory=list)
    index: int = 0
    stela: "Stela | None" = field(default=None, repr=False)

    @property
    def ref(self) -> str:
        return f"{self.stela.id}#{self.id}"

    @property
    def abspath(self) -> Path:
        return self.stela.root / self.path

    @property
    def title(self) -> str:
        return self.summary or self.id


@dataclass
class Stela:
    id: str
    spec: str
    root: Path
    manifest_path: Path
    source: str
    version: str | None = None
    description: str = ""
    describes: str | None = None
    versions: str = "*"
    uses: list[dict] = field(default_factory=list)
    overlays: list[dict] = field(default_factory=list)
    checks_allow: list[str] = field(default_factory=list)
    render_targets: list[str] = field(default_factory=lambda: ["agents-md"])
    render_vendor: bool = False
    git: dict = field(default_factory=dict)  # {"git": url, "rev": requested, "commit": resolved} when fetched with git
    inscriptions: list[Inscription] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    origin: str = ""
    rank: int = 0
    order: int = 0
    subdir: str = ""

    def get(self, ins_id: str) -> Inscription | None:
        return next((i for i in self.inscriptions if i.id == ins_id), None)


def _strs(value, where: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise StelaError(f"{where} must be an array of strings")
    return list(value)


def _inside(root: Path, rel: str) -> bool:
    try:
        (root / rel).resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _parse_when(raw, where: str) -> When:
    if raw is None:
        return When()
    if not isinstance(raw, dict):
        raise StelaError(f"{where}.when must be a table")
    unknown = set(raw) - WHEN_KEYS
    if unknown:
        raise StelaError(f"{where}.when has unknown keys: {', '.join(sorted(unknown))}")
    deps = []
    for d in raw.get("deps", []) or []:
        if isinstance(d, str):
            deps.append(DepSelector(normalize_purl(d)))
        elif isinstance(d, dict) and "purl" in d:
            scope = d.get("scope", "workspace")
            if scope not in ("workspace", "import"):
                raise StelaError(f"{where}.when.deps scope must be 'workspace' or 'import'")
            versions = d.get("versions", "*")
            parse_vers(versions)
            deps.append(DepSelector(normalize_purl(d["purl"]), versions, scope))
        else:
            raise StelaError(f"{where}.when.deps entries must be purl strings or {{ purl, versions?, scope? }}")
    for t in raw.get("tasks", []) or []:
        if t not in TASKS and "." not in t:
            raise StelaError(f"{where}.when.tasks: unknown task {t!r} (extension tasks must contain a dot)")
    imported = raw.get("imported", False)
    if not isinstance(imported, bool):
        raise StelaError(f"{where}.when.imported must be a boolean")
    return When(_strs(raw.get("paths"), f"{where}.when.paths"), _strs(raw.get("langs"), f"{where}.when.langs"),
                _strs(raw.get("tasks"), f"{where}.when.tasks"), deps, imported)


def load_stela(manifest_path: Path, source: str, root: Path | None = None) -> Stela:
    """Load and validate one stela.toml. `root` is the directory content paths are relative to."""
    manifest_path = Path(manifest_path)
    root = Path(root or manifest_path.parent)
    try:
        data = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise StelaError(f"{manifest_path}: {e}") from e
    where = str(manifest_path)
    head = data.get("stela")
    if not isinstance(head, dict):
        raise StelaError(f"{where}: missing [stela] table")
    spec = head.get("spec")
    if spec not in SPEC_VERSIONS:
        raise StelaError(f"{where}: unsupported spec {spec!r} (this resolver supports {', '.join(sorted(SPEC_VERSIONS))})")
    describes = normalize_purl(head["describes"]) if "describes" in head else None
    if source == "overlay" and not describes:
        raise StelaError(f"{where}: an overlay stela needs [stela].describes")
    raw_id = head.get("id") or describes
    if not raw_id:
        raise StelaError(f"{where}: [stela].id is required")
    versions = head.get("versions", "*")
    parse_vers(versions)
    s = Stela(id=normalize_purl(raw_id), spec=spec, root=root, manifest_path=manifest_path, source=source,
              version=head.get("version"), description=head.get("description", ""), describes=describes,
              versions=versions)
    for key in sorted(set(data) - TOP_KEYS):
        s.warnings.append(f"{where}: unknown top-level key {key!r} ignored")

    def locations(key: str) -> list[dict]:
        out = []
        for loc in data.get(key, []) or []:
            if not isinstance(loc, dict) or ("path" in loc) == ("git" in loc) or ("git" in loc and "rev" not in loc):
                raise StelaError(f"{where}: each [[{key}]] needs either path, or git with rev")
            out.append(loc)
        return out

    s.uses, s.overlays = locations("use"), locations("overlay")
    s.checks_allow = _strs((data.get("checks") or {}).get("allow"), f"{where} [checks].allow")
    vendor = (data.get("render") or {}).get("vendor", False)
    if not isinstance(vendor, bool):
        raise StelaError(f"{where}: [render].vendor must be true or false")
    s.render_vendor = vendor
    targets = (data.get("render") or {}).get("targets")
    if targets is not None:
        targets = _strs(targets, f"{where} [render].targets")
        bad = [t for t in targets if t not in RENDER_TARGETS]
        if bad:
            raise StelaError(f"{where}: unknown render target(s): {', '.join(bad)}")
        s.render_targets = targets

    seen: set[str] = set()
    for n, raw in enumerate(data.get("inscription", []) or []):
        w = f"{where} [[inscription]] #{n + 1}"
        if not isinstance(raw, dict):
            raise StelaError(f"{w}: must be a table")
        unknown = set(raw) - INSCRIPTION_KEYS
        if unknown:
            raise StelaError(f"{w}: unknown keys: {', '.join(sorted(unknown))}")
        ins_id, kind, path = raw.get("id"), raw.get("kind"), raw.get("path")
        if not isinstance(ins_id, str) or not ID_RE.match(ins_id):
            raise StelaError(f"{w}: id must match {ID_RE.pattern}")
        w = f"{where} inscription {ins_id!r}"
        if ins_id in seen:
            raise StelaError(f"{w}: duplicate id")
        seen.add(ins_id)
        if kind not in CORE_KINDS and not (isinstance(kind, str) and "." in kind):
            raise StelaError(f"{w}: unknown kind {kind!r}")
        if not isinstance(path, str) or not path or not _inside(root, path):
            raise StelaError(f"{w}: path must be a relative path inside the stela directory")
        if not (root / path).exists():
            s.warnings.append(f"{w}: {path} does not exist")
        load = raw.get("load", "on-demand")
        if load not in ("always", "on-demand"):
            raise StelaError(f"{w}: load must be 'always' or 'on-demand'")
        tool = raw.get("tool")
        if kind == "check":
            if not isinstance(tool, str) or not tool or "/" in tool or "\\" in tool:
                raise StelaError(f"{w}: a check needs tool = a bare executable name")
        covers = _strs(raw.get("covers"), f"{w}.covers")
        if kind == "eval" and not covers:
            raise StelaError(f"{w}: an eval needs covers")
        locked = bool(raw.get("locked", False))
        if locked and source in ("dependency", "overlay"):
            s.warnings.append(f"{w}: locked is ignored in {source} stelae")
            locked = False
        when = _parse_when(raw.get("when"), w)
        if when.imported and source not in ("dependency", "overlay"):
            s.warnings.append(f"{w}: when.imported only applies to dependency and overlay stelae; ignored")
            when.imported = False
        overrides = _strs(raw.get("overrides"), f"{w}.overrides")
        for ref in overrides:
            split_ref(ref)
        overrides = ["#".join((normalize_purl(r.split("#")[0]), r.split("#")[1])) for r in overrides]
        tokens = raw.get("tokens")
        if tokens is not None and (not isinstance(tokens, int) or tokens < 0):
            raise StelaError(f"{w}: tokens must be a non-negative integer")
        ins = Inscription(id=ins_id, kind=kind, path=path, summary=raw.get("summary", ""), load=load,
                          tokens=tokens, locked=locked, overrides=overrides, when=when, tool=tool,
                          args=_strs(raw.get("args"), f"{w}.args"), covers=covers, index=n, stela=s)
        s.inscriptions.append(ins)
    for ins in s.inscriptions:
        missing = [c for c in ins.covers if c not in seen]
        if missing:
            raise StelaError(f"{where} inscription {ins.id!r}: covers unknown ids: {', '.join(missing)}")
    return s
