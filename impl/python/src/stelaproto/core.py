"""Core model of the Stela protocol: purl, vers, globs, languages and manifests (SPEC §3)."""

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
TOP_KEYS = {"stela", "use", "overlay", "checks", "render", "facts", "trust", "labeler", "labels", "inscription"}
ROOT_ONLY_KEYS = {"use", "overlay", "checks", "render", "facts", "trust", "labeler", "labels"}
INSCRIPTION_KEYS = {"id", "kind", "path", "summary", "load", "tokens", "locked",
                    "overrides", "when", "tool", "args", "covers"}
WHEN_KEYS = {"paths", "langs", "tasks", "deps", "imported"}
RENDER_TARGETS = ("agents-md", "claude", "copilot", "cursor")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
# Characters an agent reads but a reviewer does not see (SPEC §10.7): Unicode tags, bidirectional controls and
# invisible characters. ZWJ and ZWNJ (U+200C, U+200D) are left out: scripts and emoji need them.
HIDDEN_RE = re.compile("[\u061c\u200b\u200e\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff"
                       "\U000e0000-\U000e007f]")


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
    if CONTROL_RE.search(path):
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


def slug(text: str) -> str:
    """The file-name form of an id or a ref: `pkg:npm/@acme/ui-kit` -> `pkg-npm-acme-ui-kit`."""
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")


def split_ref(ref: str) -> tuple[str, str]:
    base, sep, ins_id = ref.rpartition("#")
    if not sep or not ID_RE.match(ins_id):
        raise StelaError(f"not an inscription ref (expected <purl>#<id>): {ref!r}")
    return normalize_purl(base), ins_id


# ------------------------------------------------------------------ versions (vers, SPEC §3.6)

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
            raise StelaError(f"invalid version constraint: {spec!r} ('*' stands alone)")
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


# ------------------------------------------------------------------ globs (SPEC §3.7)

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
    "dart": [".dart"], "java": [".java"], "js": [".js", ".mjs", ".cjs", ".jsx"], "kotlin": [".kt", ".kts"],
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
    """Globs for files of these langs. `.vue` and `.svelte` files are also `ts` (Appendix A)."""
    exts = [ext for lang in langs for ext in LANG_EXTS.get(lang, []) + ([".vue", ".svelte"] if lang == "ts" else [])]
    return [f"**/*{ext}" for ext in dict.fromkeys(exts)]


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
    hidden: str = ""  # where its delivered text has hidden characters (SPEC §10.7), or ""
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
    checks_allow: dict[str, list[str]] = field(default_factory=dict)  # [checks.allow]: tool -> its arguments
    trust_packages: list[str] = field(default_factory=list)  # [trust] packages: purl patterns whose stelas are read
    trust_signers: str | None = None  # [trust] signers: an SSH allowed-signers file for git sources
    labelers: list[dict] = field(default_factory=list)       # [[labeler]]
    labels_block: list[str] = field(default_factory=lambda: ["suspicious"])  # [labels] block
    labels: list[tuple[str, str, str]] = field(default_factory=list)  # (value, labeler, note) applied to this stela
    tables: set[str] = field(default_factory=set)            # the top-level keys the manifest has
    render_targets: list[str] = field(default_factory=lambda: ["agents-md"])
    render_vendor: bool = False
    render_budget: int = 4000   # [render] budget: tokens of global always content before a warning
    render_demote: bool = False  # [render] demote: over budget, turn the least specific inlined content into pointers
    facts_sbom: list[str] | None = None  # [facts] sbom: CycloneDX files to read deps from; None = defaults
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


def _line(value, where: str) -> str:
    """A one-line string, such as a summary: no line breaks or other control characters."""
    if not isinstance(value, str) or CONTROL_RE.search(value):
        raise StelaError(f"{where} must be one line of text")
    return value


def links_outside(root: Path, directory: Path) -> Path | None:
    """The first file under `directory` that resolves outside `root`, through a symbolic link, or None."""
    top = root.resolve()
    return next((f for f in directory.rglob("*") if not f.resolve().is_relative_to(top)), None)


def find_hidden(text: str) -> tuple[int, str] | None:
    """(line, code point) of the first hidden character in `text`, or None. A leading byte-order mark is fine."""
    m = HIDDEN_RE.search(text, 1 if text.startswith("\ufeff") else 0)
    return (text.count("\n", 0, m.start()) + 1, f"U+{ord(m.group()):04X}") if m else None


def hidden_text(ins: "Inscription") -> str:
    """Where the text an agent reads from `ins` has a hidden character (SPEC §10.7), or ""."""
    found = find_hidden(ins.summary)
    if found:
        return f"hidden character {found[1]} in its summary"
    if ins.kind == "instructions":
        files = [ins.abspath]
    elif ins.kind == "skill":
        files = sorted(f for f in ins.abspath.rglob("*") if f.is_file())
    else:
        return ""  # checks go to a tool, evals to a runner; neither is delivered to an agent
    for f in files:
        try:
            found = find_hidden(f.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, OSError):
            continue  # not text
        if found:
            rel = f.relative_to(ins.stela.root).as_posix()
            return f"hidden character {found[1]} in {rel}, line {found[0]}"
    return ""


def _inside(root: Path, rel: str) -> bool:
    try:
        (root / rel).resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _unversioned(purl: str, where: str) -> str:
    base, version = split_purl(purl)
    if version:
        raise StelaError(f"{where}.when.deps: {purl!r} carries a version; use versions = \"…\" instead")
    return base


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
            deps.append(DepSelector(_unversioned(d, where)))
        elif isinstance(d, dict) and "purl" in d:
            scope = d.get("scope", "workspace")
            if scope not in ("workspace", "import"):
                raise StelaError(f"{where}.when.deps scope must be 'workspace' or 'import'")
            versions = d.get("versions", "*")
            parse_vers(versions)
            deps.append(DepSelector(_unversioned(d["purl"], where), versions, scope))
        else:
            raise StelaError(f"{where}.when.deps entries must be purl strings or {{ purl, versions?, scope? }}")
    for lang in raw.get("langs", []) or []:
        if lang not in LANG_EXTS:
            raise StelaError(f"{where}.when.langs: unknown language {lang!r} (SPEC Appendix A)")
    for t in raw.get("tasks", []) or []:
        if t not in TASKS and "." not in t:
            raise StelaError(f"{where}.when.tasks: unknown task {t!r} (extension tasks must contain a dot)")
    imported = raw.get("imported", False)
    if not isinstance(imported, bool):
        raise StelaError(f"{where}.when.imported must be a boolean")
    paths = [_line(g, f"{where}.when.paths entry") for g in _strs(raw.get("paths"), f"{where}.when.paths")]
    return When(paths, _strs(raw.get("langs"), f"{where}.when.langs"),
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
              version=head.get("version"), description=_line(head.get("description", ""), f"{where}: description"),
              describes=describes,
              versions=versions)
    for key in sorted(set(data) - TOP_KEYS):
        s.warnings.append(f"{where}: unknown top-level key {key!r} ignored")

    def locations(key: str) -> list[dict]:
        out = []
        for loc in data.get(key, []) or []:
            if not isinstance(loc, dict) or ("path" in loc) == ("git" in loc) or ("git" in loc and "rev" not in loc):
                raise StelaError(f"{where}: each [[{key}]] needs either path, or git with rev")
            for k in ("git", "rev", "path"):  # never read as an option of git (SPEC §10.6)
                if k in loc and (not isinstance(loc[k], str) or not loc[k] or loc[k].startswith("-")
                                 or CONTROL_RE.search(loc[k])):
                    raise StelaError(f"{where}: [[{key}]] {k} = {loc[k]!r} is not a valid {k}")
            out.append(loc)
        return out

    s.tables = set(data)
    s.uses, s.overlays, s.labelers = locations("use"), locations("overlay"), locations("labeler")
    checks = data.get("checks") or {}
    allow = checks.get("allow", {}) if isinstance(checks, dict) else None
    if not isinstance(allow, dict) or set(checks) - {"allow"}:
        raise StelaError(f"{where}: [checks.allow] maps each tool to the arguments it runs with")
    for tool, args in allow.items():
        if "/" in tool or "\\" in tool:
            raise StelaError(f"{where}: [checks.allow] {tool!r} must be a bare executable name")
        s.checks_allow[tool] = _strs(args, f"{where} [checks.allow].{tool}")
    trust = data.get("trust") or {}
    if not isinstance(trust, dict) or set(trust) - {"packages", "signers"}:
        raise StelaError(f"{where}: [trust] takes packages and signers")
    s.trust_packages = [p if p.endswith("*") else normalize_purl(p)
                        for p in _strs(trust.get("packages"), f"{where} [trust].packages")]
    if not isinstance(trust.get("signers", ""), str):
        raise StelaError(f"{where}: [trust].signers must be a path")
    s.trust_signers = trust.get("signers")
    labels = data.get("labels") or {}
    if not isinstance(labels, dict) or set(labels) - {"block"}:
        raise StelaError(f"{where}: [labels] takes only block")
    if "block" in labels:
        s.labels_block = _strs(labels["block"], f"{where} [labels].block")
    vendor = (data.get("render") or {}).get("vendor", False)
    if not isinstance(vendor, bool):
        raise StelaError(f"{where}: [render].vendor must be true or false")
    s.render_vendor = vendor
    budget = (data.get("render") or {}).get("budget", 4000)
    demote = (data.get("render") or {}).get("demote", False)
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < 0:
        raise StelaError(f"{where}: [render].budget must be a number of tokens")
    if not isinstance(demote, bool):
        raise StelaError(f"{where}: [render].demote must be true or false")
    s.render_budget, s.render_demote = budget, demote
    targets = (data.get("render") or {}).get("targets")
    if targets is not None:
        targets = _strs(targets, f"{where} [render].targets")
        bad = [t for t in targets if t not in RENDER_TARGETS]
        if bad:
            raise StelaError(f"{where}: unknown render target(s): {', '.join(bad)}")
        s.render_targets = targets
    facts = data.get("facts") or {}
    if not isinstance(facts, dict) or set(facts) - {"sbom"}:
        raise StelaError(f"{where}: [facts] takes only sbom")
    if "sbom" in facts:
        s.facts_sbom = _strs(facts["sbom"], f"{where} [facts].sbom")
        if any(p.startswith("/") or ".." in PurePosixPath(p).parts for p in s.facts_sbom):
            raise StelaError(f"{where}: [facts].sbom paths must stay inside the workspace")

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
        target = root / path
        if not target.exists():
            raise StelaError(f"{w}: {path} does not exist")
        if kind == "skill" and not (target / "SKILL.md").is_file():
            raise StelaError(f"{w}: a skill is a directory with a SKILL.md")
        if kind == "instructions" and not target.is_file():
            raise StelaError(f"{w}: instructions are a Markdown file")
        escaping = links_outside(root, target) if target.is_dir() else None
        if escaping:
            raise StelaError(f"{w}: {escaping.relative_to(root)} links outside the stela directory")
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
            s.warnings.append(f"{w}: locked is ignored in {source} stelas")
            locked = False
        when = _parse_when(raw.get("when"), w)
        if when.imported and source not in ("dependency", "overlay"):
            s.warnings.append(f"{w}: when.imported only applies to dependency and overlay stelas; ignored")
            when.imported = False
        overrides = _strs(raw.get("overrides"), f"{w}.overrides")
        for ref in overrides:
            split_ref(ref)
        overrides = ["#".join((normalize_purl(r.split("#")[0]), r.split("#")[1])) for r in overrides]
        tokens = raw.get("tokens")
        if tokens is not None and (not isinstance(tokens, int) or tokens < 0):
            raise StelaError(f"{w}: tokens must be a non-negative integer")
        ins = Inscription(id=ins_id, kind=kind, path=path, summary=_line(raw.get("summary", ""), f"{w}: summary"),
                          load=load, tokens=tokens, locked=locked, overrides=overrides, when=when, tool=tool,
                          args=_strs(raw.get("args"), f"{w}.args"), covers=covers, index=n, stela=s)
        ins.hidden = hidden_text(ins)
        if ins.hidden:
            s.warnings.append(f"{w}: {ins.hidden}: text an agent reads but a reviewer does not see"
                              + ("; not delivered" if source in ("dependency", "overlay") else ""))
        s.inscriptions.append(ins)
    for ins in s.inscriptions:
        missing = [c for c in ins.covers if c not in seen]
        if missing:
            raise StelaError(f"{where} inscription {ins.id!r}: covers unknown ids: {', '.join(missing)}")
    return s
