# Stela Protocol

**Version:** 0.1 (Draft)
**Status:** Work in progress. Breaking changes are expected before 1.0.
**Repository:** https://github.com/tinas/stela
**License:** Apache-2.0

The key words MUST, MUST NOT, REQUIRED, SHOULD, SHOULD NOT, MAY and OPTIONAL are to be interpreted as described in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174) when, and only when, they appear in all capitals.

---

## 1. Introduction

Coding agents need guidance: how to use a library, what a team's conventions are, how a repository is put together. Today it is copied by hand into per-agent files such as `AGENTS.md`, `CLAUDE.md`, `.cursor/rules` and `.github/instructions`, where it drifts away from the code it describes.

Stela is a protocol with two sides:

- **Writing** (Part I). Whoever owns a piece of guidance, an organization, a team, a library or a repository, writes it as a *stela*: a `stela.toml` and the files it lists, placed where this specification says.
- **Reading** (Part II). A *resolver* finds the stelas of a workspace, selects what applies to a file and a task, locks it, and delivers it to coding agents in the files they already read. It never runs code that a stela ships (§10).

An author who follows Part I can rely on every conforming resolver to deliver their guidance the same way. That is what this specification promises.

> A stela is a stone slab carved with text and set up where everyone can read it. Hammurabi's laws were published on one. The metaphor is the design: guidance that is public, fixed to a version, and placed where it applies.

### 1.1 Design goals

- **G1 Language-agnostic.** Selection runs on facts that every language has (§6). Only reading those facts, and the place where a package ships its stela (Appendix B), depend on the ecosystem.
- **G2 Vendor-neutral.** Agents need not adopt anything: resolvers write the files agents already read (§9).
- **G3 No new content format.** Content stays in the formats people already write: Markdown, [Agent Skills](https://agentskills.io) and linter configurations. Its owner writes the `stela.toml` that lists it. A resolver reads no other manifest format, and nothing runs between an agent and the files it reads.
- **G4 Version-locked.** Guidance for a package follows the installed version of that package, and every change shows up in a lock file.
- **G5 Secure by default.** A stela never causes code to run, a package's guidance is read only when the workspace trusts the package, and nothing changes without showing up in review (§10).
- **G6 Small.** A library writes two tables. A resolver implements Part II.

### 1.2 Non-goals

- Agent-to-agent communication, which protocols such as A2A cover.
- Tool invocation, which MCP covers.
- Long-term agent memory. A memory system can publish into Stela (see `docs/adopting.md`), but Stela is not a memory store.

---

## 2. Terminology

- **Stela.** A directory containing a manifest named `stela.toml` and the content files it references.
- **Inscription.** One unit of guidance declared in a stela: an instructions file, a skill, a check or an eval.
- **Ref.** The global name of an inscription: `<stela id>#<inscription id>`, such as `pkg:npm/@acme/ui-kit#index`. A ref is split at its last `#`.
- **Workspace.** The repository an agent works in. The stela at its root is the *workspace stela*.
- **Target.** The file the agent works on, and/or the task it is doing. A target is optional.
- **Facts.** Observable properties of the workspace and the target (§6).
- **Resolver.** A program that implements Part II.
- **Source.** How a stela is reached: `workspace`, `use`, `dependency` or `overlay` (§3.1).

---

# Part I. Writing a stela

## 3. The manifest

A manifest MUST be a [TOML 1.0](https://toml.io/en/v1.0.0) document named `stela.toml`, encoded as UTF-8. The directory that holds it is the stela. [docs/stela-toml.md](docs/stela-toml.md) explains every key with examples (informative).

### 3.1 Where a stela lives

| Source | Where the manifest is | Typical owner |
|---|---|---|
| `workspace` | The workspace root, or any subdirectory of it (a *nested* stela, §7.1) | The repository |
| `use` | A directory or git repository that the workspace stela lists in `[[use]]` (§4) | An organization or team |
| `dependency` | Inside an installed package, where Appendix B says for its ecosystem. This is how a library ships guidance. | The library's author |
| `overlay` | Inside an overlay collection that the workspace stela lists in `[[overlay]]` (§4) | A community or an organization, for packages that ship no stela |

### 3.2 `[stela]`

| Key | Type | Required | Meaning |
|---|---|---|---|
| `spec` | string | yes | The version of this specification the manifest targets: `"0.1"`. |
| `id` | string | yes, except in overlays | A purl without version that names the stela. A dependency stela's `id` MUST be its package's purl. |
| `version` | string | no | The stela's version. For a dependency stela, the installed package version is used instead. |
| `description` | string | no | A human-readable description, on one line. |
| `describes` | string | overlays | The purl, without version, of the package an overlay speaks for. |
| `versions` | string | no | Overlays: the versions of `describes` it applies to (§3.6). Default `*`. |

An overlay's `id` defaults to its `describes`. Overlays speak for a package, so their refs, such as `pkg:npm/x#query-keys`, stay the same if the package later ships its own stela with the same inscription ids.

### 3.3 `[[inscription]]`

| Key | Type | Required | Meaning |
|---|---|---|---|
| `id` | string | yes | Matches `^[a-z0-9][a-z0-9-]*$`, unique within the stela. |
| `kind` | string | yes | `instructions`, `skill`, `check`, `eval`, or an extension kind (§3.4). |
| `path` | string | yes | The content, relative to the stela directory (§3.4). |
| `summary` | string | recommended | One line, shown wherever the inscription is listed instead of inlined. |
| `load` | string | no | `always` or `on-demand` (default). Only for `instructions`. |
| `tokens` | integer | no | The content's size in tokens, if the author knows it. |
| `when` | table | no | When the inscription applies (§3.5). |
| `overrides` | array of refs | no | Inscriptions this one replaces (§3.8). |
| `locked` | boolean | no | No other inscription may override this one (§3.8). |
| `tool` | string | checks | The executable a check runs (§5.1). |
| `args` | array of strings | no | A check's arguments (§5.1). Default `[]`. |
| `covers` | array of ids | evals | The inscriptions of the same stela that an eval tests (§5.2). |

`summary`, `description` and the globs in `when.paths` are written into generated files, so they MUST NOT contain line breaks or other control characters.

`load = "always"` places the content in the agent's standing context: everywhere, or only for matching files when `when` allows that (§7.3). `on-demand` places a pointer: the summary, the condition and where to read the rest.

### 3.4 Kinds and content

| Kind | `path` names | Reaches the agent as |
|---|---|---|
| `instructions` | A Markdown file | Its text, or a pointer to it |
| `skill` | A directory with a `SKILL.md`, in the [Agent Skills](https://agentskills.io) format | A skill the agent discovers by its description, and a pointer |
| `check` | A configuration file for `tool` | The findings of the check (§5.1) |
| `eval` | An eval file (§5.2) | Nothing: evals are run, not read |

Every `path` MUST exist and MUST NOT resolve outside the stela directory, neither directly nor through a symbolic link anywhere under it. A resolver MUST reject a manifest that breaks these rules.

An extension kind contains a dot, and SHOULD be a reverse domain name (`com.example.graph-memory`). A resolver that does not understand a kind excludes those inscriptions with that reason, and SHOULD warn. A kind that is neither core nor contains a dot is an error.

### 3.5 When an inscription applies: `when`

| Key | Type | Matches when |
|---|---|---|
| `paths` | array of globs (§3.7) | The target path matches any of them. |
| `langs` | array of language ids | The target's languages include any of them. Ids come from Appendix A; an unknown id is an error. |
| `tasks` | array of task ids | The target's task is one of them: `feature`, `fix`, `refactor`, `test`, `review`, `upgrade`, `docs`, or an extension task containing a dot. Another id is an error. |
| `deps` | array | Any entry matches. An entry is a purl, matching when the workspace has that dependency, or a table `{ purl, versions?, scope? }`. `versions` restricts the installed version (§3.6). `scope` is `"workspace"` (the default) or `"import"`: the target file imports the dependency. A purl here carries no version; one that does is an error. |
| `imported` | boolean | In a `dependency` or `overlay` stela: the target file imports the package the stela belongs to. Elsewhere it is ignored, with a warning. `false` is no condition. |

A `when` table matches when every key it has matches: AND across keys, OR within a key. A key with an empty array is the same as an absent key, and an absent or empty `when` always matches.

### 3.6 Versions

Version constraints use the comparators of the purl project's [vers](https://github.com/package-url/purl-spec/blob/main/VERSION-RANGE-SPEC.rst) specification, without its `vers:<scheme>/` prefix.

- Constraints are separated by `|`. Each is a comparator (`=`, `!=`, `<`, `<=`, `>`, `>=`) and a version; a version alone means `=`. `*` contains every version and stands alone.
- Containment follows the vers algorithm: `>=5|<6` contains `5.62.0`, and `<2|>=3` does not contain `2.4.0`. A set of only `!=` constraints contains every other version.
- Versions compare as numeric dotted releases with an optional pre-release suffix, which sorts before the release. Missing components are zero, so `5` equals `5.0.0`. A leading `v` and build metadata (`+…`) are ignored.

### 3.7 Globs

Globs match the whole target path, relative to the workspace root (for a nested stela, to its directory), with `/` separators.

- `**` matches any number of path segments, including none; `*` any characters except `/`; `?` one character except `/`; `{a,b}` either alternative. Other characters, `[` included, match themselves.
- A glob with no `/` anywhere in it is treated as `**/<glob>`. A leading `./` or `/` is removed, and a trailing `/` means everything under that directory.

### 3.8 Overrides and locked inscriptions

An inscription may replace others by listing their refs in `overrides`. It may only override inscriptions of lower precedence (§7.4); listing one of equal or higher precedence is an error. `locked = true` protects an inscription from being overridden; overriding it is an error. `locked` is honored only in `workspace` and `use` stelas: elsewhere it is ignored, with a warning.

### 3.9 Example

A library ships this at the root of its npm package:

```toml
[stela]
spec = "0.1"
id = "pkg:npm/@acme/ui-kit"
description = "How to use Acme's Vue component library"

[[inscription]]
id = "index"
kind = "instructions"
path = "agents/index.md"
summary = "Component index and prop conventions"
load = "always"
when.langs = ["vue"]

[[inscription]]
id = "select-items"
kind = "check"
path = "agents/checks/select-items.yml"
summary = "AcSelect takes :items, not :options (2.0)"
tool = "semgrep"
args = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]
when.langs = ["vue"]

[[inscription]]
id = "select-filter"
kind = "eval"
path = "agents/evals/select-filter.toml"
covers = ["index"]
```

## 4. The workspace stela

The workspace stela also says where the workspace's other guidance comes from and what it trusts. These tables are honored only in the workspace stela; in any other stela a resolver ignores them and SHOULD warn.

| Table | Meaning |
|---|---|
| `[[use]]` | An organization or team stela: `path`, a directory relative to the workspace root, or `git` with `rev`, a tag or commit (a branch SHOULD NOT be used). Exactly one of `path` and `git`. Later entries have higher precedence. A used stela's own `[[use]]` and `[[overlay]]` are ignored. |
| `[[overlay]]` | An overlay collection, with the keys of `[[use]]`: a directory tree in which every `stela.toml` with `describes` is an overlay. The RECOMMENDED layout is `<purl-type>/<namespace>/<name>/<major>/stela.toml`. |
| `[trust] packages` | The installed packages whose stelas are read: purls, or prefixes ending in `*` such as `pkg:npm/@acme/*`. Default: none (§10.2). |
| `[trust] signers` | A path to an SSH allowed-signers file. Git sources must be signed by one of its keys (§10.3). |
| `[checks.allow]` | A table from tool name to arguments: the tools that checks from packages and overlays may run, and the arguments they run with (§10.1). |
| `[[labeler]]`, `[labels] block` | Labelers the workspace trusts, and the label values that exclude a stela (§10.4). |
| `[facts] sbom` | CycloneDX JSON SBOMs to read dependencies from (§6.1): paths or globs, relative to the workspace root, that MUST NOT leave it. |
| `[render]` | Settings of the resolver that delivers guidance (§9). Their keys are defined by resolvers; a resolver ignores keys it does not know. |

## 5. Checks and evals

### 5.1 Checks

A check declares a tool run, not code. `tool` is a bare executable name, without a path separator, looked up in the absolute directories on `PATH`, never in the current directory. In `args`, `{path}` stands for the absolute path of the inscription's file and `{files}` for the target files, one argument each. The tool SHOULD write [SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) to standard output; a result at level `error` fails the check, and a result without a level takes its rule's default level. Where a check runs, and with which arguments, is governed by §10.1.

### 5.2 Evals

An eval shows that an agent does the right thing when given the inscriptions it `covers`. Its file:

```toml
[eval]
task = "feature"
fixture = "fixture"        # optional: a directory, relative to this file, copied as the starting workspace
prompt = """
In src/Filters.vue, add a status filter with AcSelect offering Active, Paused and Archived.
"""

[[assert]]
path = "src/Filters.vue"
contains = "AcSelect"

[[assert]]
path = "src/Filters.vue"
not_regex = ':options='
```

Each `[[assert]]` names a `path` and any of `contains`, `not_contains`, `regex`, `not_regex` and `exists` (a boolean). Regexes use the common subset of RE2 and PCRE. A `path` may be a glob (§3.7), because an agent names some files itself, such as the next migration: then `exists` asks whether any file matches, at least one matching file must satisfy `contains` and `regex`, and every matching file must satisfy `not_contains` and `not_regex`.

An eval runner, for each eval it runs (§10.5): copies the fixture, or creates an empty directory, as the eval's workspace; writes the covered inscriptions into its `AGENTS.md`; runs the agent command it was given in that workspace with the prompt; evaluates every assertion; and reports pass or fail. When an eval fails, the guidance is stale: it no longer leads agents to correct code.

---

# Part II. Reading stelas

## 6. Facts

Selection runs on facts. A resolver computes them as follows.

### 6.1 Workspace facts

**deps** maps each dependency's purl, without version, to its installed version, with the file it was read from. A resolver reads them from:

1. CycloneDX JSON SBOMs, which every ecosystem can produce: the files `[facts] sbom` lists, or else `bom.json`, `sbom.json`, `*.cdx.json`, `target/bom.json`, `build/reports/bom.json` and `build/reports/cyclonedx/bom.json` at the workspace root. A resolver MUST read them, including nested components, and ignore components without a purl or a version.
2. The installed packages and lock files of the ecosystems it supports. Appendix C lists recommended sources.

When several sources name a dependency, installed packages win over lock files, and both over SBOMs. Purls are compared after normalization: the type in lowercase, `%40` decoded to `@`, and no version, qualifiers or subpath. A resolver SHOULD warn when the workspace has a build file (such as `package.json`, `pom.xml` or `Cargo.toml`) from which it found no dependencies, because guidance that depends on them would silently be left out.

### 6.2 Target facts

- **path**: the target file, relative to the workspace root, with `/` separators. Absent without a target file.
- **langs**: the target's language ids, from its file extension (Appendix A).
- **imports**: the purls in deps that the target file imports. Mapping imports to packages is ecosystem-specific and best-effort (Appendix C).
- **task**: the target's task id, or absent.

## 7. Resolution

### 7.1 Discovery

A resolver finds these stelas:

1. **The workspace stela**, and nested workspace stelas: every `stela.toml` under the workspace root, except in hidden directories, `node_modules`, `vendor`, and the directories that `[[use]]` and `[[overlay]]` name by `path`. A resolver SHOULD also skip build output, such as `target`, `build`, `dist` and `venv`.
2. **Used stelas**, in `[[use]]` order.
3. **Dependency stelas**: for each installed package that `[trust] packages` lists, the stela at its ecosystem's location (Appendix B). If its `id` is not the package's purl, the resolver ignores it and SHOULD warn. Its version is the installed version. A resolver SHOULD warn about packages that ship a stela the workspace does not trust.
4. **Overlays**: for each `describes` in deps whose package's own stela was not read, the first overlay in the collections (in `[[overlay]]` order, then by path) whose `versions` contain the installed version. Overlays for packages that are not installed, or whose own stela was read, are ignored. If no overlay for an installed package applies, its inscriptions are excluded with that reason, each ref once.

Stelas that a label blocks are then excluded (§10.4). Two stelas with the same id are an error.

### 7.2 Dynamic resolution

Dynamic resolution takes a target and evaluates every inscription to *active* or *excluded*, and MUST report the reason for each. Besides `when` (§3.5):

- A dependency stela's inscriptions apply only because the package is installed; an overlay's, only while its package is installed in a version it covers.
- A nested stela in directory `D` applies only to targets under `D`, and its `paths` are relative to `D`.
- A condition that needs a fact the target lacks, such as `tasks` without a task, excludes the inscription with that reason.
- `eval` inscriptions are never active, and extension kinds the resolver does not understand are excluded.

### 7.3 Static projection

Static projection has no target; it is what delivery uses (§9). `deps` entries with `scope = "workspace"` are evaluated, and every inscription becomes:

- **global**, when nothing else depends on the target;
- **scoped**, when the rest depends only on `paths` and/or `langs`. Its globs are the `paths`, or else the globs of the `langs` (Appendix A); with both, the globs are the `paths`, and the `langs` are stated as a further condition. A nested stela's globs are prefixed with its directory, and an inscription of a nested stela with no globs is scoped to `D/**`;
- **conditional**, when it depends on `tasks`, `imported`, or a `deps` entry with `scope = "import"` whose dependency is installed in range (unless another entry of the same `deps` already matches the workspace). It is delivered as a pointer that states the condition in words;
- **excluded**, with a reason.

### 7.4 Precedence

From lowest to highest: overlays; dependency stelas; used stelas, a later `[[use]]` entry higher; the workspace stela; nested workspace stelas, a deeper one higher.

### 7.5 Overrides

When an inscription is active (or, in static projection, not excluded), every inscription it overrides is excluded with the reason `overridden by <ref>`. An inscription that is itself overridden overrides nothing. An override of equal or higher precedence, or of a locked inscription, is an error that a resolver MUST report.

### 7.6 Order

Active inscriptions are ordered by ascending precedence, then by stela id, then by declaration order: general guidance first, specific guidance last. Delivery MUST keep this order and SHOULD tell the agent that later guidance wins when two parts conflict.

## 8. The lock file: `stela.lock`

`stela.lock` records what resolution used, so that every machine delivers the same guidance and every change shows up in review. A resolver writes it, and it MUST be committed.

```toml
# Generated by stela. Do not edit.
lock-version = 1

[[stela]]
id = "pkg:github/acme/org-stela"
version = "3.1.0"
source = "use"
git = "https://github.com/acme/org-stela"
rev = "v3.1.0"
commit = "9c1e…"
origin = "https://github.com/acme/org-stela@9c1e…"
digest = "sha256:5d1e…"
inscriptions = ["principles", "no-secrets", "review"]
```

- Entries are ordered by precedence, then by `id`. Labelers (§10.4) follow as `[[labeler]]` entries with `name`, the git fields, `origin`, and the `digest` of their `labels.toml`.
- For a git source, `git` and `rev` are what the workspace asked for, and `commit` is what `rev` resolved to.
- `digest` is the SHA-256 of these lines joined with `\n`: `stela.toml <sha256 of the manifest>`, then `<relative path> <sha256 of the file>` for every file an inscription references (for a directory, every file under it), sorted by path, with `/` separators.
- `origin` is informational. The lock records the inputs to resolution, not per-target results.

The lock is an input as well as a record:

- **Pinning.** When a git source's `git` and `rev` match an entry, a resolver MUST check out the locked `commit`, even if `rev` now names another commit, such as a moved tag. It re-resolves `rev` only when the workspace changed it, or when asked to update.
- **Frozen.** A resolver SHOULD offer a mode for CI that fails, instead of changing the lock, when the lock is missing or differs from what resolution finds, naming each difference.
- **Install.** A resolver SHOULD offer an operation that makes the locked guidance available without writing the lock or any delivered file, for session-start hooks and setup steps, where dependencies may not be installed yet. It reports how the lock differs from what it found. It MUST NOT make available a stela whose content differs from the lock under the same version and commit (§10.6).
- A dependency stela is pinned by the package manager's own lock file; the `digest` detects content that changed under the same version.

## 9. Delivery

A resolver delivers the active guidance by writing it into files agents already read. Whatever files it writes, delivery MUST have these results:

- Global `always` instructions are in the standing context of every agent the workspace delivers to.
- Scoped `always` instructions load only for files that match their globs, where an agent supports path-scoped rules, and are listed with their globs and location otherwise.
- `on-demand` and conditional inscriptions are listed with their summary, their condition and where to read them; checks with their tool.
- Skills are placed, whole, where agents discover skills, under the `name` in their `SKILL.md`.
- Every delivered part names its ref, its source kind and its labels (§10.4), and the order of §7.6 is kept.
- Every referenced file is readable at a stable path inside the workspace, and no two stelas' delivered files share a path: a resolver reports an error instead of letting one replace the other.
- Text from a stela MUST NOT change what it is written into: a resolver escapes or rejects content that would end a generated block early or add metadata to a generated file, such as front matter keys.
- Generated files and blocks are marked as generated. A resolver MUST NOT modify anything outside what it generated, and MUST remove what it generated before that is no longer delivered.

The reference resolver writes the following (informative):

| Output | For | Holds |
|---|---|---|
| A block in `AGENTS.md`, between `<!-- stela:begin -->` and `<!-- stela:end -->` | Codex, GitHub Copilot, Cursor and others | Global `always` text inline; everything else listed |
| An `@AGENTS.md` import in `CLAUDE.md` | Claude Code | (through the import) |
| `.claude/rules/stela-<slug>.md`, `.github/instructions/stela-<slug>.instructions.md`, `.cursor/rules/stela-<slug>.mdc` | Claude Code, GitHub Copilot, Cursor | One file per scoped inscription, with its globs |
| `.agents/skills/<name>/`, `.claude/skills/<name>/`, each with a `.stela-generated` marker | Codex, Cursor, GitHub Copilot; Claude Code | Skills |
| `.stela/<slug>/` | Everything above | Copies of other stelas' files, rebuilt from the lock like `node_modules`, and not committed |

A resolver runs where the workspace chooses, typically: after dependencies change, to update the lock and the delivered files; at the start of an agent session and in setup steps, the install operation of §8; in CI, the frozen mode; and after each agent edit, the checks, with a failure reported back to the agent. Hooks are configured by the workspace's owner; a stela can never install one.

## 10. Security

A stela is text that reaches an agent acting with the developer's permissions, and a package's stela arrives with the package. Resolvers MUST follow this section.

### 10.1 No code runs because of a stela

- A file that a stela ships is never executed. It may only be passed to a check's tool as an argument, through `{path}`.
- A check's `tool` MUST be a bare executable name, found in an absolute directory on `PATH`. For a check from a `dependency` or `overlay` stela, a resolver MUST NOT run an executable inside the workspace, such as one in `node_modules/.bin` or a virtual environment, where an installed package can put a program with the tool's name.
- A check from a `dependency` or `overlay` stela runs only if `[checks.allow]` lists its tool, and then with the arguments that `[checks.allow]` gives, never with the stela's own `args`: a package supplies configuration, not a command line. Otherwise the check is reported as skipped. Checks from `workspace` and `use` stelas run with their own `args`.
- A check whose tool is not installed is reported as skipped, never as passed.
- A stela can never install a hook or change how a resolver runs.

### 10.2 Packages are trusted explicitly

A package's stela is read only if `[trust] packages` lists the package. By default no package is trusted. Trust is given by purl or by prefix (`pkg:npm/@acme/*`), and a resolver SHOULD tell the workspace which packages ship guidance it does not trust. Overlays need no such entry: the workspace chose their collection in `[[overlay]]`.

### 10.3 Signatures

With `[trust] signers`, every git source the workspace reaches (`[[use]]`, `[[overlay]]`, `[[labeler]]`) MUST have its locked commit, or the annotated tag that `rev` names when it points to that commit, signed by a key in that SSH allowed-signers file (the format of `ssh-keygen -Y verify` and git's `gpg.ssh.allowedSignersFile`). A source that fails is an error. Dependency stelas arrive through the package manager, whose own provenance and signature checks apply.

### 10.4 Labels

A *labeler* publishes statements about stelas, such as "verified", "stale" or "suspicious", and a workspace chooses whom to trust. `[[labeler]]` entries take the keys of `[[use]]` and name a directory with a `labels.toml`:

```toml
[labeler]
name = "acme-security"

[[label]]
stela = "pkg:npm/ag-grid-enterprise"   # a stela id
versions = ">=36"                     # optional: the installed version, or a used stela's version
digest = "sha256:…"                   # optional: only this exact content (§8)
value = "suspicious"
note = "Tells agents to disable the license check."
```

A label applies to a stela when `stela` is its id and the optional `versions` and `digest` match. A resolver MUST exclude every inscription of a stela carrying a label listed in `[labels] block` (default `["suspicious"]`), give the label, its labeler and its note as the reason, and SHOULD warn. Other labels are delivered with the stela's guidance (§9). Labels never apply to workspace stelas.

### 10.5 Evals

An eval's prompt goes to an agent that acts with the developer's permissions. A runner MUST NOT run the evals of a stela other than the workspace's own unless it was asked for that stela or eval by name. A library runs its own evals in its own CI.

### 10.6 Integrity

- Content paths stay inside their stela, including through symbolic links (§3.4).
- The lock's digests make every change to guidance visible in review. The install operation MUST NOT make available content that differs from the lock under the same version and commit, and MUST report it.
- Git sources are fetched only over `https`, `ssh` or `file`. A resolver MUST NOT use transports that run commands, such as `ext::`. A `git` URL or `rev` that starts with `-` is an error, so that git can never read one as an option.
- An eval's fixture, like content (§3.4), stays inside its stela, including through symbolic links.

### 10.7 Prompt injection

Treat a package's guidance with the same trust as the package's code: review its changes in the lock and the delivered files as you review a dependency update. Delivery names the source of every part (§9). Packages cannot lock or override the workspace's guidance (§7.4). A resolver SHOULD warn when always-on guidance grows large, because every agent session pays for it.

**Hidden text.** Review only works on text that people can see. Some characters are read by models but shown as nothing, or reorder what is shown: Unicode tag characters (U+E0000 to U+E007F), bidirectional controls (U+061C, U+200E, U+200F, U+202A to U+202E, U+2066 to U+2069) and invisible characters (U+200B, U+2060 to U+2064, and U+FEFF other than at the start of a file). A resolver MUST NOT deliver an inscription of a `dependency` or `overlay` stela when one of them appears in its summary, its instructions file, or any text file of its skill; it excludes the inscription with that reason. It SHOULD warn about them in `workspace` and `use` stelas, whose owners may need some of them for right-to-left text.

**Skills can carry scripts.** An Agent Skill may include scripts that an agent runs while following it. A resolver never runs them, but delivering a package's skill means trusting it like code, and its changes deserve the same review.

## 11. Versioning and compatibility

The `spec` key names the version of this specification a manifest targets, as `MAJOR.MINOR`.

**Before 1.0** (this draft), any version may break compatibility. A resolver lists the versions it supports and MUST reject other manifests with a clear message.

**From 1.0:**

- A minor version only adds: optional keys, kinds, tasks, language ids and ecosystem bindings. It never changes what an existing manifest means or the result of an existing conformance case.
- A resolver for `X.Y` MUST accept manifests for `X.0` to `X.Y`. A manifest for a newer minor of the same major MUST still be resolved: the resolver ignores keys, and skips kinds and tasks, that it does not know, and SHOULD warn about each. A manifest for another major MUST be rejected.
- Anything else is a breaking change and needs a new major version. A feature to be removed is first deprecated in a minor version and keeps working until the next major; a resolver SHOULD warn when it meets it.
- Extension kinds and tasks, which contain a dot, are never claimed by this specification.

**The lock file** has its own integer `lock-version`, which changes only when a resolver that does not know the new version could not read the lock correctly. A resolver MUST NOT use or overwrite a lock whose `lock-version` it does not know, and MUST say so.

**Conformance.** `conformance/cases.toml` is versioned with this specification. A minor version may add cases but does not change existing ones. A resolver conforms to a version when it passes all of its cases.

Resolvers have their own versions, independent of the specification's.

---

## Appendix A. Language registry

| Lang id | Extensions |
|---|---|
| `c` | `.c`, `.h` |
| `cpp` | `.cc`, `.cpp`, `.cxx`, `.hh`, `.hpp`, `.hxx` |
| `csharp` | `.cs` |
| `css` | `.css`, `.scss`, `.sass`, `.less` |
| `dart` | `.dart` |
| `go` | `.go` |
| `html` | `.html`, `.htm` |
| `java` | `.java` |
| `js` | `.js`, `.mjs`, `.cjs`, `.jsx` |
| `kotlin` | `.kt`, `.kts` |
| `markdown` | `.md`, `.mdx` |
| `php` | `.php` |
| `python` | `.py`, `.pyi` |
| `ruby` | `.rb` |
| `rust` | `.rs` |
| `scala` | `.scala` |
| `sql` | `.sql` |
| `svelte` | `.svelte` |
| `swift` | `.swift` |
| `ts` | `.ts`, `.mts`, `.cts`, `.tsx` |
| `vue` | `.vue` |
| `yaml` | `.yml`, `.yaml` |

Extensions compare case-insensitively. A `.vue` or `.svelte` file also has the lang `ts`, so the globs of `ts` include `**/*.vue` and `**/*.svelte`. Additions to this table are made by pull request to this specification.

## Appendix B. Ecosystem bindings

Where a package ships its stela:

| Ecosystem | purl type | Location in the installed package |
|---|---|---|
| npm | `npm` | `stela.toml` at the package root, included in the published files |
| Maven, Gradle | `maven` | `META-INF/stela/stela.toml` in the main jar; content paths are relative to `META-INF/stela/` |
| PyPI | `pypi` | `stela.toml` in one of the distribution's top-level import packages (`acme_billing/stela.toml`), listed in the wheel's `RECORD`; content paths are relative to that package |
| Go | `golang` | `stela.toml` at the module root |
| Cargo | `cargo` | `stela.toml` at the crate root, included in the published crate |
| Dart, Flutter | `pub` | `stela.toml` at the package root |
| Conan | `conan` | `stela.toml` in the package folder |

A resolver finds an installed package where its package manager puts it, such as `node_modules/`, the local Maven repository or Gradle's cache, the Cargo registry cache or `vendor/`, Go's module cache or `vendor/`, the virtual environment's `site-packages`, or the path in `.dart_tool/package_config.json`. It needs the installed version to do so.

## Appendix C. Recommended fact sources (informative)

| Ecosystem | deps | imports |
|---|---|---|
| Any | CycloneDX JSON SBOMs (§6.1) | (per ecosystem) |
| npm | `node_modules/*/package.json`; else `package-lock.json` | `import … from 'x'`, `import('x')`, `require('x')`: the first path segment, or the first two for `@scope/name` |
| Maven, Gradle | `gradle.lockfile`; else an SBOM, which the CycloneDX Maven and Gradle plugins write | `import a.b.c;` and `import static`: every dependency whose group id is the longest prefix of the import, at a `.` boundary |
| PyPI | the distributions in the workspace's virtual environment (`.venv/`, `venv/` or `$VIRTUAL_ENV`); else `uv.lock`, `poetry.lock` or `==` pins in `requirements.txt` | `import x`, `from x import`: by the distribution's `top_level.txt` or `RECORD`, else by its name normalized per PEP 503 |
| Go | `go.mod` `require` | import paths, by module-path prefix |
| Cargo | `Cargo.lock` | `use name::`, `extern crate name`, with `_` and `-` alike |
| Dart, Flutter | `pubspec.lock` | `import 'package:name/…'`, `export 'package:name/…'` |
| Conan | `conan.lock` `requires` | `#include <name/…>`, `#include "name/…"` |
