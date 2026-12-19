"""Core model of the Stela protocol: purl, vers, globs, languages and manifests (SPEC §3)."""

from __future__ import annotations

import difflib
import functools
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

SPEC_VERSIONS = {"0.2"}
CORE_KINDS = {"instructions", "skill", "check", "eval"}
TASKS = {"feature", "fix", "refactor", "test", "review", "upgrade", "docs"}
SOURCES = ("workspace", "use", "package")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
TOP_KEYS = {"stela", "use", "guide", "label", "security", "facts", "render"}
# How a repository reads guidance. Honored only where the stela is the workspace, and ignored, like npm's
# devDependencies, when another repository uses it (SPEC §4.1).
WORKSPACE_KEYS = {"use", "security", "facts", "render"}
STELA_KEYS = {"spec", "id", "description"}
USE_KEYS = {"from", "checks"}
GUIDE_KEYS = {"id", "kind", "path", "description", "load", "locked", "overrides", "when", "tool", "args", "covers"}
WHEN_KEYS = {"paths", "tasks", "deps", "imports"}
LABEL_KEYS = {"about", "value", "versions", "digest", "note"}
RENDER_KEYS = {"agents", "budget", "demote"}
AGENTS = ("agents-md", "claude", "copilot", "cursor")
# purl types that name a git repository, which a resolver fetches at the tag or commit after `@` (SPEC §4)
REPO_TYPES = {"github", "gitlab", "bitbucket", "generic"}
REPO_HOSTS = {"github": "https://github.com", "gitlab": "https://gitlab.com", "bitbucket": "https://bitbucket.org"}
GIT_SCHEMES = ("https://", "ssh://", "file://")
# Tables of spec 0.1, with where their content went in spec 0.2.
REMOVED_TABLES = {
    "overlay": 'use the repository with [[use]] from = "pkg:github/<org>/<repo>@<tag>"; its stela.toml selects '
               "each package with when.deps or when.imports and versions",
    "trust": 'trust packages with [[use]] from = "pkg:npm/@acme/*", one entry each, and move signers to [security]',
    "checks": "give the tools a source's checks may run as checks.<tool> = [...] on its [[use]] entry",
    "labeler": 'use the labeler\'s repository with [[use]] from = "pkg:github/<org>/<repo>@<tag>"; its stela.toml '
               "declares its [[label]] tables",
    "labels": "move block to [security]",
}
# Tables that 0.2.0-alpha.1 named otherwise: one unit of guidance was an inscription (D39).
RENAMED_TABLES = {"inscription": "guide", "inscriptions": "guide"}
# Keys that drafts of spec 0.2 had, with what replaced them: an error that says how to update.
MOVED = {
    "[stela]": {"version": "remove it: a repository's version is the tag in its [[use]] from, and a package's is "
                           "the installed version",
                "describes": 'guidance about a package is an ordinary stela: select the package in each guide '
                             'with when.deps or when.imports = [{ purl = "…", versions = "…" }]',
                "versions": 'give the versions in when.deps or when.imports = [{ purl = "…", versions = "…" }]',
                "overlays": "list the guidance as [[guide]] tables of this stela, or each folder as its own "
                            "[[use]] from"},
    "[[guide]]": {"summary": "write description", "tokens": "remove it: the resolver estimates the size"},
    "when": {"langs": 'list the files in when.paths, such as when.paths = ["**/*.vue"]',
             "imported": 'write when.imports = ["<the package\'s purl>"]'},
    "[[use]]": {"git": 'write from = "pkg:github/<org>/<repo>@<tag>"', "rev": "write the tag after @ in from",
                "path": 'write from = "./<folder>" or from = "../<folder>"',
                "packages": 'write from = "pkg:npm/@acme/*", one [[use]] entry for each'},
    "[render]": {"targets": "write agents", "vendor": "remove it: .stela/ is never committed, and holds only what the agent files name"},
    "[[label]]": {"stela": "write about"},
}
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
# Characters an agent reads but a reviewer does not see (SPEC §10.7): Unicode tags, bidirectional controls and
# invisible characters. ZWJ and ZWNJ (U+200C, U+200D) are left out: scripts and emoji need them.
HIDDEN_RE = re.compile("[\u061c\u200b\u200e\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff"
                       "\U000e0000-\U000e007f]")


class StelaError(Exception):
    """A manifest or resolution error the user has to fix."""


def unknown_keys(found, allowed: set[str], moved: dict[str, str] | None = None) -> str:
    """`descripton (did you mean description?), summary (write description)` for the keys in `found` that are
    not `allowed`, or ""."""
    out = []
    for key in sorted(set(found) - allowed):
        if moved and key in moved:
            out.append(f"{key} ({moved[key]})")
            continue
        close = difflib.get_close_matches(key, sorted(allowed), n=1, cutoff=0.6)
        out.append(f"{key} (did you mean {close[0]}?)" if close else key)
    return ", ".join(out)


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


def purl_qualifiers(value: str) -> dict[str, str]:
    """The qualifiers of a purl (`?repository_url=…&vcs_url=…`), keys in lower case, values decoded."""
    rest = value[4:].split("#", 1)[0]
    if "?" not in rest:
        return {}
    pairs = (pair.partition("=") for pair in rest.split("?", 1)[1].split("&") if pair)
    return {k.lower(): unquote(v) for k, _, v in pairs}


def short_name(purl: str) -> str:
    """pkg:npm/@tanstack/vue-query -> @tanstack/vue-query"""
    return purl.split("/", 1)[1] if "/" in purl else purl


def slug(text: str) -> str:
    """The file-name form of an id or a ref: `pkg:npm/@acme/ui-kit` -> `pkg-npm-acme-ui-kit`."""
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")


def split_ref(ref: str) -> tuple[str, str]:
    base, sep, ins_id = ref.rpartition("#")
    if not sep or not ID_RE.match(ins_id):
        raise StelaError(f"not a guide ref (expected <purl>#<id>): {ref!r}")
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


# ------------------------------------------------------------------ languages (for reading imports, Appendix B)

LANG_EXTS: dict[str, list[str]] = {
    "c": [".c", ".h"], "cpp": [".cc", ".cpp", ".cxx", ".hh", ".hpp", ".hxx"], "dart": [".dart"], "go": [".go"],
    "java": [".java"], "js": [".js", ".mjs", ".cjs", ".jsx"], "kotlin": [".kt", ".kts"], "python": [".py", ".pyi"],
    "rust": [".rs"], "scala": [".scala"], "ts": [".ts", ".mts", ".cts", ".tsx"], "vue": [".vue"],
    "svelte": [".svelte"],
}
EXT_LANG = {ext: lang for lang, exts in LANG_EXTS.items() for ext in exts}


def langs_for(path: str) -> set[str]:
    """The languages whose import syntax a file may use, by its extension. Not part of the manifest: `when`
    selects files by `paths`. A `.vue` or `.svelte` file imports like TypeScript."""
    ext = PurePosixPath(path).suffix.lower()
    langs = {EXT_LANG[ext]} if ext in EXT_LANG else set()
    if ext in (".vue", ".svelte"):
        langs.add("ts")
    return langs


# ------------------------------------------------------------------ manifest model (SPEC §3)

@dataclass
class DepSelector:
    purl: str
    versions: str = "*"


@dataclass
class When:
    paths: list[str] = field(default_factory=list)
    tasks: list[str] = field(default_factory=list)
    deps: list[DepSelector] = field(default_factory=list)
    imports: list[DepSelector] = field(default_factory=list)


@dataclass
class Guide:
    id: str
    kind: str
    path: str
    description: str = ""
    load: str = "always"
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
        return self.description or self.id


@dataclass
class Stela:
    id: str
    spec: str
    root: Path
    manifest_path: Path
    source: str               # workspace | use | package (SPEC §3.1)
    description: str = ""
    version: str | None = None  # set by the resolver: the tag a repository is used at, or the installed version
    uses: list[dict] = field(default_factory=list)  # [[use]] entries, each with from and checks
    signers: str | None = None  # [security] signers: an SSH allowed-signers file for repositories
    labels_block: list[str] = field(default_factory=lambda: ["suspicious"])  # [security] block
    allow: dict[str, list[str]] = field(default_factory=dict)  # checks of the [[use]] entry that brought this stela
    checks_off: bool = False   # its [[use]] entry says checks = {}: its checks are not run, on purpose
    declared_labels: list[dict] = field(default_factory=list)  # [[label]]: what this stela says about others
    labels: list[tuple[str, str, str]] = field(default_factory=list)  # (value, labeler, note) applied to this stela
    render_agents: list[str] = field(default_factory=lambda: list(AGENTS))  # every agent
    render_budget: int = 4000   # [render] budget: tokens of global always content before a warning
    render_demote: bool = False  # [render] demote: over budget, turn the least specific inlined content into pointers
    facts_sbom: list[str] = field(default_factory=list)  # [facts] sbom: CycloneDX files to read deps from
    via: str = ""             # the [[use]] from that brought this stela, for stela.lock
    commit: str = ""          # for a repository: the commit its tag resolved to
    guides: list[Guide] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    origin: str = ""
    rank: int = 0
    order: int = 0

    def get(self, ins_id: str) -> Guide | None:
        return next((i for i in self.guides if i.id == ins_id), None)


def _strs(value, where: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise StelaError(f"{where} must be an array of strings")
    return list(value)


def _line(value, where: str) -> str:
    """A one-line string, such as a description: no line breaks or other control characters."""
    if not isinstance(value, str) or CONTROL_RE.search(value):
        raise StelaError(f"{where} must be one line of text")
    return value


def _table(key: str, many: bool) -> str:
    """A table as it is written: `[[use]]` for an array of tables, `[render]` for one."""
    return f"[[{key}]]" if many else f"[{key}]"


def links_outside(root: Path, directory: Path) -> Path | None:
    """The first file under `directory` that resolves outside `root`, through a symbolic link, or None."""
    top = root.resolve()
    return next((f for f in directory.rglob("*") if not f.resolve().is_relative_to(top)), None)


def find_hidden(text: str) -> tuple[int, str] | None:
    """(line, code point) of the first hidden character in `text`, or None. A leading byte-order mark is fine."""
    m = HIDDEN_RE.search(text, 1 if text.startswith("\ufeff") else 0)
    return (text.count("\n", 0, m.start()) + 1, f"U+{ord(m.group()):04X}") if m else None


def hidden_text(ins: "Guide") -> str:
    """Where the text an agent reads from `ins` has a hidden character (SPEC §10.7), or ""."""
    found = find_hidden(ins.description)
    if found:
        return f"hidden character {found[1]} in its description"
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


def _selectors(raw, where: str) -> list[DepSelector]:
    """when.deps or when.imports: purls without a version, or { purl, versions }."""
    out = []
    for d in _list(raw, where):
        if isinstance(d, dict) and "scope" in d:
            raise StelaError(f'{where}: scope is gone; a file that imports the package is when.imports = ["<purl>"]')
        if isinstance(d, str):
            purl, versions = d, "*"
        elif isinstance(d, dict) and "purl" in d and not set(d) - {"purl", "versions"}:
            purl, versions = d["purl"], d.get("versions", "*")
            parse_vers(versions)
        else:
            raise StelaError(f"{where} entries are purls, or {{ purl, versions }}")
        base, version = split_purl(purl)
        if version:
            raise StelaError(f'{where}: {purl!r} carries a version; write {{ purl = "{base}", versions = "…" }}')
        out.append(DepSelector(base, versions))
    return out


def _list(value, where: str) -> list:
    if value is None:
        return []
    if not isinstance(value, list):
        raise StelaError(f"{where} must be an array")
    return value


def _parse_when(raw, where: str) -> When:
    if raw is None:
        return When()
    if not isinstance(raw, dict):
        raise StelaError(f"{where}.when must be a table")
    unknown = unknown_keys(raw, WHEN_KEYS, MOVED["when"])
    if unknown:
        raise StelaError(f"{where}.when has unknown keys: {unknown}")
    for t in raw.get("tasks", []) or []:
        if t not in TASKS and "." not in t:
            raise StelaError(f"{where}.when.tasks: unknown task {t!r}: the tasks are {', '.join(sorted(TASKS))}, or an "
                             "extension task that contains a dot")
    paths = [_line(g, f"{where}.when.paths entry") for g in _strs(raw.get("paths"), f"{where}.when.paths")]
    return When(paths, _strs(raw.get("tasks"), f"{where}.when.tasks"),
                _selectors(raw.get("deps"), f"{where}.when.deps"),
                _selectors(raw.get("imports"), f"{where}.when.imports"))


def _use_entry(loc, where: str) -> dict:
    """One [[use]] entry: `from` names a repository at a tag (a purl with @), installed packages (a purl, or a
    prefix ending in `*`), or a folder (./ or ../); `checks` gives the commands its checks may run (SPEC §4)."""
    if not isinstance(loc, dict):
        raise StelaError(f"{where} must be a table")
    unknown = unknown_keys(loc, USE_KEYS, MOVED["[[use]]"])
    if unknown:
        raise StelaError(f"{where} has unknown keys: {unknown}")
    src = loc.get("from")
    example = ('a purl, such as from = "pkg:github/acme/org-stela@v1.0.0" or from = "pkg:npm/@acme/*", or a folder, '
               'such as from = "../org-stela"')
    if not isinstance(src, str) or not src or CONTROL_RE.search(src):
        raise StelaError(f"{where} needs from: {example}")
    out: dict = {"from": src, "checks": {}}
    if src.startswith("pkg:"):
        base, version = split_purl(src)
        type_ = base[4:].split("/", 1)[0]
        quals = purl_qualifiers(src)
        if type_ in REPO_TYPES:
            if not version:
                raise StelaError(f'{where}: {src} needs the tag or commit to read, after @: from = "{base}@v1.0.0"')
            if version.startswith("-") or "*" in base:
                raise StelaError(f"{where}: {src} is not a repository at a tag or commit")
            if "vcs_url" in quals:
                url = quals["vcs_url"].removeprefix("git+")
            elif "repository_url" in quals:
                url = quals["repository_url"].rstrip("/") + "/" + base.split("/", 1)[1]
            elif type_ in REPO_HOSTS:
                url = f"{REPO_HOSTS[type_]}/{base.split('/', 1)[1]}"
            else:
                raise StelaError(f"{where}: {src}: a pkg:generic repository needs its address, such as "
                                 "?vcs_url=git+https://git.example.com/org/repo.git")
            if not url.startswith(GIT_SCHEMES) or CONTROL_RE.search(url):   # never ext::, which runs commands
                raise StelaError(f"{where}: {src}: a repository is read over https, ssh or file, not {url!r}")
            out.update(kind="repo", base=base, rev=version, url=url)
        else:
            if version:
                raise StelaError(f"{where}: {src}: a package's version is the one installed; write {base}, "
                                 "without @" + version)
            if quals:
                raise StelaError(f"{where}: {src}: only a repository's purl takes qualifiers")
            out.update(kind="packages", pattern=base)
    elif src.startswith(("./", "../")):
        out.update(kind="path", path=src)
    else:
        raise StelaError(f"{where}: from = {src!r} is neither a purl nor a folder: write {example}")
    checks = loc.get("checks", {})
    if not isinstance(checks, dict):
        raise StelaError(f"{where}: checks maps each tool to the arguments it runs with")
    for tool, args in checks.items():
        if "/" in tool or "\\" in tool:
            raise StelaError(f"{where}: checks.{tool} must be a bare executable name")
        out["checks"][tool] = _strs(args, f"{where}: checks.{tool}")
    out["checks_off"] = "checks" in loc and not checks
    return out


def _label(raw, where: str) -> dict:
    """One [[label]]: what a labeler says about a stela (SPEC §10.4)."""
    if not isinstance(raw, dict):
        raise StelaError(f"{where} must be a table")
    unknown = unknown_keys(raw, LABEL_KEYS, MOVED["[[label]]"])
    if unknown:
        raise StelaError(f"{where} has unknown keys: {unknown}")
    if not isinstance(raw.get("about"), str) or not isinstance(raw.get("value"), str):
        raise StelaError(f"{where} needs about (a stela id) and value")
    parse_vers(raw.get("versions", "*"))
    for k in ("value", "note", "digest"):
        if k in raw:
            _line(raw[k], f"{where}: {k}")
    return {**raw, "about": normalize_purl(raw["about"])}


def default_id(path: str) -> str:
    """A guide's id when it gives none: its file or directory name, without extensions."""
    name = PurePosixPath(path.rstrip("/")).name.split(".")[0].lower()
    return re.sub(r"[^a-z0-9]+", "-", name).strip("-")


def _workspace_tables(s: Stela, data: dict, where: str) -> None:
    """[[use]], [security], [facts] and [render]: how this stela's own repository reads guidance (SPEC §4)."""
    s.uses = [_use_entry(loc, f"{where}: [[use]] #{n + 1}") for n, loc in enumerate(_list(data.get("use"), "[[use]]"))]
    security = data.get("security") or {}
    if not isinstance(security, dict) or set(security) - {"signers", "block"}:
        raise StelaError(f"{where}: [security] takes signers and block")
    if "signers" in security:
        s.signers = _line(security["signers"], f"{where}: security.signers")
    if "block" in security:
        s.labels_block = _strs(security["block"], f"{where}: security.block")
    render = data.get("render") or {}
    if not isinstance(render, dict):
        raise StelaError(f"{where}: [render] must be a table")
    unknown = unknown_keys(render, RENDER_KEYS, MOVED["[render]"])
    if unknown:
        raise StelaError(f"{where}: [render] has unknown keys: {unknown}")
    budget, demote = render.get("budget", 4000), render.get("demote", False)
    if not isinstance(budget, int) or isinstance(budget, bool) or budget < 0:
        raise StelaError(f"{where}: render.budget must be a number of tokens")
    if not isinstance(demote, bool):
        raise StelaError(f"{where}: render.demote must be true or false")
    s.render_budget, s.render_demote = budget, demote
    if "agents" in render:
        agents = _strs(render["agents"], f"{where}: render.agents")
        bad = [a for a in agents if a not in AGENTS]
        if bad:
            raise StelaError(f"{where}: render.agents: unknown {', '.join(bad)}; the agents are {', '.join(AGENTS)}")
        s.render_agents = agents
    facts = data.get("facts") or {}
    if not isinstance(facts, dict) or set(facts) - {"sbom"}:
        raise StelaError(f"{where}: [facts] takes only sbom")
    s.facts_sbom = _strs(facts.get("sbom"), f"{where}: facts.sbom")
    if any(p.startswith("/") or ".." in PurePosixPath(p).parts for p in s.facts_sbom):
        raise StelaError(f"{where}: facts.sbom paths must stay inside the workspace")


def load_stela(manifest_path: Path, source: str, root: Path | None = None) -> Stela:
    """Load and validate one stela.toml, as a stela of `source` (SPEC §3.1). `root` is the directory content
    paths are relative to."""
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
    if spec is None:
        raise StelaError(f"{where}: [stela] needs spec, the specification version it is written for: "
                         f'spec = "{max(SPEC_VERSIONS)}"')
    if not isinstance(spec, str):
        raise StelaError(f'{where}: [stela] spec is a string: spec = "{max(SPEC_VERSIONS)}", in quotes')
    if spec not in SPEC_VERSIONS:
        hint = ("; spec 0.2 folded [trust] and [[labeler]] into [[use]] from, and overlays into ordinary stelas, "
                "see CHANGELOG.md"
                if spec == "0.1" else "")
        raise StelaError(f"{where}: unsupported spec {spec!r} (this resolver supports "
                         f"{', '.join(sorted(SPEC_VERSIONS))}){hint}")
    unknown = unknown_keys(head, STELA_KEYS, MOVED["[stela]"])
    if unknown:
        raise StelaError(f"{where}: [stela] has unknown keys: {unknown}")
    for key in sorted(set(data) & set(REMOVED_TABLES)):
        raise StelaError(f"{where}: {_table(key, isinstance(data[key], list))} is not part of spec 0.2: "
                         f"{REMOVED_TABLES[key]}")
    for key in sorted(set(data) & set(RENAMED_TABLES)):
        raise StelaError(f"{where}: {_table(key, True)} is now {_table(RENAMED_TABLES[key], True)}: rename the "
                         "tables; their keys stay the same")
    for key in sorted(set(data) - TOP_KEYS):   # a [[guides]] typo would otherwise deliver nothing, quietly
        close = difflib.get_close_matches(key, sorted(TOP_KEYS), n=1, cutoff=0.6)
        raise StelaError(f"{where}: unknown table {_table(key, isinstance(data[key], list))}"
                         + (f" (did you mean {_table(close[0], close[0] in ('use', 'guide', 'label'))}?)"
                            if close else "; a stela.toml has [stela], [[guide]], [[use]], [[label]], "
                            "[security], [facts] and [render]"))
    raw_id = head.get("id")
    if not raw_id:
        raise StelaError(f"{where}: [stela].id is required")
    if not isinstance(raw_id, str) or not raw_id.startswith("pkg:"):
        raise StelaError(f"{where}: [stela] id is a package URL, not {raw_id!r}: pkg:github/<org>/<repository> "
                         "for a repository, or the package's own purl for a library, such as pkg:npm/@acme/ui-kit")
    s = Stela(id=normalize_purl(raw_id), spec=spec, root=root, manifest_path=manifest_path, source=source,
              description=_line(head.get("description", ""), f"{where}: description"))
    # What a stela says about others: labels count only at the root of a [[use]] repository or folder.
    if source == "use":
        s.declared_labels = [_label(raw, f"{where}: [[label]] #{n + 1}")
                             for n, raw in enumerate(_list(data.get("label"), "[[label]]"))]
    # How its own repository reads guidance: honored only where it is the workspace (SPEC §4.1).
    if source == "workspace":
        _workspace_tables(s, data, where)
    theirs = source == "package"   # a package's stela only adds: it cannot lock or override (SPEC §3.8)

    seen: set[str] = set()
    for n, raw in enumerate(_list(data.get("guide"), "[[guide]]")):
        w = f"{where} [[guide]] #{n + 1}"
        if not isinstance(raw, dict):
            raise StelaError(f"{w}: must be a table")
        unknown = unknown_keys(raw, GUIDE_KEYS, MOVED["[[guide]]"])
        if unknown:
            raise StelaError(f"{w}: unknown keys: {unknown}")
        path = raw.get("path")
        if not isinstance(path, str) or not path or not _inside(root, path):
            raise StelaError(f"{w}: path must be a relative path inside the stela directory")
        target = root / path
        if not target.exists():
            raise StelaError(f"{w}: {path} does not exist")
        ins_id = raw.get("id", default_id(path))   # default: the file or directory name
        if not isinstance(ins_id, str) or not ID_RE.match(ins_id):
            raise StelaError(f"{w}: id must match {ID_RE.pattern}" + ("" if "id" in raw else
                             f"; {path} gives no usable id, so set one"))
        w = f"{where} guide {ins_id!r}"
        if ins_id in seen:
            raise StelaError(f"{w}: duplicate id" + ("" if "id" in raw else
                             f" (taken from the name of {path}); set id on one of them"))
        seen.add(ins_id)
        kind = raw.get("kind", "skill" if target.is_dir() else "instructions")   # default: by what path is
        if kind not in CORE_KINDS and not (isinstance(kind, str) and "." in kind):
            raise StelaError(f"{w}: unknown kind {kind!r}")
        for key, owner in (("tool", "check"), ("args", "check"), ("covers", "eval")):
            if key in raw and kind != owner:
                raise StelaError(f"{w}: {key} is only for kind = \"{owner}\"")
        if kind == "skill" and not (target / "SKILL.md").is_file():
            raise StelaError(f"{w}: a skill is a directory with a SKILL.md")
        if kind == "instructions" and not target.is_file():
            raise StelaError(f"{w}: instructions are a Markdown file")
        escaping = links_outside(root, target) if target.is_dir() else None
        if escaping:
            raise StelaError(f"{w}: {escaping.relative_to(root)} links outside the stela directory")
        load = raw.get("load", "always")
        if load not in ("always", "on-demand"):
            raise StelaError(f"{w}: load must be 'always' or 'on-demand'")
        tool = raw.get("tool")
        if kind == "check":
            if not isinstance(tool, str) or not tool or "/" in tool or "\\" in tool:
                raise StelaError(f"{w}: a check needs tool = a bare executable name")
        covers = _strs(raw.get("covers"), f"{w}.covers")
        if kind == "eval" and not covers:
            raise StelaError(f"{w}: an eval needs covers")
        locked = raw.get("locked", False)
        if not isinstance(locked, bool):
            raise StelaError(f"{w}: locked must be true or false")
        when = _parse_when(raw.get("when"), w)
        overrides = _strs(raw.get("overrides"), f"{w}.overrides")
        for ref in overrides:
            split_ref(ref)
        overrides = ["#".join((normalize_purl(r.split("#")[0]), r.split("#")[1])) for r in overrides]
        ins = Guide(id=ins_id, kind=kind, path=path,
                          description=_line(raw.get("description", ""), f"{w}: description"),
                          load=load, locked=locked and not theirs, overrides=[] if theirs else overrides, when=when,
                          tool=tool, args=_strs(raw.get("args"), f"{w}.args"), covers=covers, index=n, stela=s)
        ins.hidden = hidden_text(ins)
        if ins.hidden:
            s.warnings.append(f"{w}: {ins.hidden}: text an agent reads but a reviewer does not see"
                              + ("" if source == "workspace" else "; not delivered"))
        s.guides.append(ins)
    for ins in s.guides:
        missing = [c for c in ins.covers if c not in seen]
        if missing:
            raise StelaError(f"{where} guide {ins.id!r}: covers unknown ids: {', '.join(missing)}")
    return s
