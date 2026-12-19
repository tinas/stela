# Stela Protocol

**Version:** 0.2 (Draft)
**Status:** Work in progress. Breaking changes are expected before 1.0.
**Repository:** https://github.com/tinas/stela
**License:** Apache-2.0

The key words MUST, MUST NOT, REQUIRED, SHOULD, SHOULD NOT, MAY and OPTIONAL are to be interpreted as described in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174) when, and only when, they appear in all capitals.

---

## 1. Introduction

Coding agents need guidance: how to use a library, what a team's conventions are, how a repository is put together. Today it is copied by hand into per-agent files such as `AGENTS.md`, `CLAUDE.md`, `.cursor/rules` and `.github/instructions`, where it drifts away from the code it describes.

Stela is a protocol with two sides:

- **Writing** (Part I). Whoever owns a piece of guidance, an organization, a team, a library or a repository, writes it as a *stela*: a `stela.toml` and the files it lists, placed where this specification says.
- **Reading** (Part II). A *resolver* reads the stelas a workspace declares, selects what applies to a file and a task, locks it, and delivers it to coding agents in the files they already read. It never runs code that a stela ships (§10).

An author who follows Part I can rely on every conforming resolver to deliver their guidance the same way. That is what this specification promises.

> A stela is a stone slab carved with text and set up where everyone can read it. Hammurabi's laws were published on one. The metaphor is the design: guidance that is public, fixed to a version, and placed where it applies.

### 1.1 Design goals

- **G1 Language-agnostic.** Selection runs on facts that every language has (§6). Only reading those facts, and the place where a package ships its stela (Appendix A), depend on the ecosystem.
- **G2 Vendor-neutral.** Agents need not adopt anything: resolvers write the files agents already read (§9).
- **G3 No new content format.** Content stays in the formats people already write: Markdown, [Agent Skills](https://agentskills.io) and linter configurations. Its owner writes the `stela.toml` that lists it. A resolver reads no other manifest format, and nothing runs between an agent and the files it reads.
- **G4 Version-locked.** Guidance for a package follows the installed version of that package, and every change shows up in a lock file.
- **G5 Secure by default.** A stela never causes code to run: only the workspace's own `stela.toml` names a command. A package's guidance is read only when the workspace names the package, and nothing changes without showing up in review (§10).
- **G6 Small.** Three tables cover what most stelas need: `[stela]` says who a stela is, `[[inscription]]` what it knows, and `[[use]]` whose guidance a workspace reads. Everything else has a default. A library writes two tables; a resolver implements Part II.
- **G7 Declared.** Nothing is read unless it is declared, and what is declared later wins, as in CSS: a workspace lists its sources in order, and each source lists what it holds. Where a file sits never decides what it means.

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
- **Source.** How a stela is reached: `workspace`, `use` or `package` (§3.1).

---

# Part I. Writing a stela

## 3. The manifest

A manifest MUST be a [TOML 1.0](https://toml.io/en/v1.0.0) document named `stela.toml`, encoded as UTF-8. The directory that holds it is the stela. [docs/stela-toml.md](docs/stela-toml.md) explains every key with examples (informative).

### 3.1 Where a stela lives

| Source | Where the manifest is | Typical owner |
|---|---|---|
| `workspace` | The workspace root | The repository |
| `use` | The root of a repository or folder that a `[[use]]` `from` names (§4) | An organization, a team, or a folder of the repository, such as a monorepo package |
| `package` | Inside an installed package that a `[[use]]` `from` names, where Appendix A says for its ecosystem. This is how a library ships guidance. | The library's author |

A resolver reads no other manifest. A `stela.toml` in a subdirectory of the workspace is read only if a `[[use]]` `from` names its folder.

Guidance about a package written by someone other than its author, such as a community's or an organization's notes for a library that ships no stela, is an ordinary `use` stela: each inscription selects the package, and its versions, with `when.deps` or `when.imports` (§3.5).

### 3.2 `[stela]`

| Key | Type | Required | Meaning |
|---|---|---|---|
| `spec` | string | yes | The version of this specification the manifest targets: `"0.2"`. |
| `id` | string | yes | A purl without version that names the stela. A package's stela's `id` MUST be its package's purl, and a repository's MUST be the purl its `[[use]]` entry names (§4). |
| `description` | string | no | A human-readable description, on one line. |

A stela has no version key: a repository's version is the tag in its `[[use]]` `from`, and a package's is the installed version.

### 3.3 `[[inscription]]`

| Key | Type | Required | Meaning |
|---|---|---|---|
| `path` | string | yes | The content, relative to the stela directory (§3.4). |
| `id` | string | no | Matches `^[a-z0-9][a-z0-9-]*$`, unique within the stela. Default: the name of `path`'s last segment up to its first `.`, in lower case, with every run of other characters replaced by `-` (`docs/agents/API_errors.md` gives `api-errors`). |
| `kind` | string | no | `instructions`, `skill`, `check`, `eval`, or an extension kind (§3.4). Default: `skill` when `path` is a directory, `instructions` otherwise. |
| `description` | string | recommended | One line, shown wherever the inscription is listed. |
| `load` | string | no | `always` (default) or `on-demand`. Only for `instructions`. |
| `when` | table | no | When the inscription applies (§3.5). |
| `overrides` | array of refs | no | Inscriptions declared before it that this one replaces (§3.8). |
| `locked` | boolean | no | No inscription declared after it may override this one (§3.8). |
| `tool` | string | checks | The executable a check runs (§5.1). |
| `args` | array of strings | no | A check's arguments where its stela is the workspace (§4.1, §5.1). Default `[]`. |
| `covers` | array of ids | evals | The inscriptions of the same stela that an eval tests (§5.2). |

A default `id` that is not valid, or that another inscription of the stela already has, is an error: the author then gives `id` explicitly. `tool` and `args` are allowed only for checks, and `covers` only for evals.

Descriptions and the globs in `when.paths` are written into generated files, so they MUST NOT contain line breaks or other control characters.

`load = "always"` names the content for the agent to read before it starts: before any task, or before it edits a file that matches `when.paths` (§7.3). `on-demand` lists it, with its description and condition, to read when relevant. A condition that an agent cannot check from a file's path, `tasks` or `imports`, always lists it.

### 3.4 Kinds and content

| Kind | `path` names | Reaches the agent as |
|---|---|---|
| `instructions` | A Markdown file | A pointer to it, or an import where the agent supports one (§9) |
| `skill` | A directory with a `SKILL.md`, in the [Agent Skills](https://agentskills.io) format | A skill the agent discovers by its description, and a pointer |
| `check` | A configuration file for `tool` | The findings of the check (§5.1) |
| `eval` | An eval file (§5.2) | Nothing: evals are run, not read |

Every `path` MUST exist and MUST NOT resolve outside the stela directory, neither directly nor through a symbolic link anywhere under it. A resolver MUST reject a manifest that breaks these rules.

An extension kind contains a dot, and SHOULD be a reverse domain name (`com.example.graph-memory`). A resolver that does not understand a kind excludes those inscriptions with that reason, and SHOULD warn. A kind that is neither core nor contains a dot is an error.

### 3.5 When an inscription applies: `when`

| Key | Type | Matches when |
|---|---|---|
| `paths` | array of globs (§3.7) | The target path matches any of them. |
| `tasks` | array of task ids | The target's task is one of them: `feature`, `fix`, `refactor`, `test`, `review`, `upgrade`, `docs`, or an extension task containing a dot. Another id is an error. |
| `deps` | array | The workspace has one of these dependencies installed. An entry is a purl, or a table `{ purl, versions }`, where `versions` restricts the installed version (§3.6). A purl here carries no version; one that does is an error. |
| `imports` | array | The target file imports one of these dependencies, installed. Entries as in `deps`. |

Each key matches one fact (§6). A `when` table matches when every key it has matches: AND across keys, OR within a key. A key with an empty array is the same as an absent key, and an absent or empty `when` always matches.

### 3.6 Versions

Version constraints use the comparators of the purl project's [vers](https://github.com/package-url/purl-spec/blob/main/VERSION-RANGE-SPEC.rst) specification, without its `vers:<scheme>/` prefix.

- Constraints are separated by `|`. Each is a comparator (`=`, `!=`, `<`, `<=`, `>`, `>=`) and a version; a version alone means `=`. `*` contains every version and stands alone.
- Containment follows the vers algorithm: `>=5|<6` contains `5.62.0`, and `<2|>=3` does not contain `2.4.0`. A set of only `!=` constraints contains every other version.
- Versions compare as numeric dotted releases with an optional pre-release suffix, which sorts before the release. Missing components are zero, so `5` equals `5.0.0`. A leading `v` and build metadata (`+…`) are ignored.

### 3.7 Globs

Globs match the whole target path, relative to the workspace root, with `/` separators, whichever stela they are written in.

- `**` matches any number of path segments, including none; `*` any characters except `/`; `?` one character except `/`; `{a,b}` either alternative. Other characters, `[` included, match themselves.
- A glob with no `/` anywhere in it is treated as `**/<glob>`. A leading `./` or `/` is removed, and a trailing `/` means everything under that directory.

### 3.8 Overrides and locked inscriptions

An inscription may replace others by listing their refs in `overrides`. It may only override inscriptions declared before it, of lower precedence (§7.4); listing one declared at the same place or later is an error. `locked = true` protects an inscription from being overridden; overriding it is an error. `overrides` and `locked` are honored only in `workspace` and `use` stelas: a package's stela only adds guidance, and a resolver ignores both there.

### 3.9 Example

A library ships this at the root of its npm package:

```toml
[stela]
spec = "0.2"
id = "pkg:npm/@acme/ui-kit"
description = "How to use Acme's Vue component library"

[[inscription]]                     # id "index", kind "instructions", load "always": the defaults
path = "agents/index.md"
description = "Component index and prop conventions"
when.paths = ["**/*.vue"]

[[inscription]]
kind = "check"
path = "agents/checks/select-items.yml"
description = "AcSelect takes :items, not :options (2.0)"
tool = "semgrep"
args = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]   # in its own repository
when.paths = ["**/*.vue"]

[[inscription]]
kind = "eval"
path = "agents/evals/select-filter.toml"
covers = ["index"]
```

## 4. Whose guidance a workspace reads: `[[use]]`

The workspace stela lists, in `[[use]]`, every source of guidance besides its own, in order: an entry declared later has higher precedence (§7.4), as a later stylesheet has in CSS. Each entry has `from`, which names one source:

| `from` | Names |
|---|---|
| A purl of a repository type, `github`, `gitlab`, `bitbucket` or `generic`, with a version: `pkg:github/acme/org-stela@v3.1.0` | A git repository, at that tag or commit. A branch SHOULD NOT be used. |
| Another purl, without a version: `pkg:npm/@acme/ui-kit`, or a prefix ending in `*`: `pkg:npm/@acme/*` | The stelas inside these installed packages (§10.2), at the installed versions. |
| A folder, starting with `./` or `../`: `../org-stela`, `./packages/web` | A folder, relative to the workspace root. |

A repository's address comes from its purl: `pkg:github/<namespace>/<name>` is `https://github.com/<namespace>/<name>`, and likewise for `gitlab` (gitlab.com) and `bitbucket` (bitbucket.org). The purl qualifier `repository_url` names another host, such as `?repository_url=https://gitlab.acme.internal`, and `vcs_url` the whole address, such as `?vcs_url=git+ssh://git@git.acme.internal/org-stela.git`. A `generic` purl needs `vcs_url`. How a machine signs in, or reaches `https` addresses over `ssh`, is git's own configuration (`url.<base>.insteadOf`), not the manifest's.

Any entry may also have `checks`: a table from tool name to arguments, the tools that checks from the stelas this entry brings may run, and the arguments they run with (§10.1).

A repository or folder MUST have a `stela.toml` at its root, as a GitHub Action has an `action.yml`. It is a used stela; a repository's `id` MUST be the purl that names it, without the version. It declares everything the source provides:

- its own `[[inscription]]` tables, such as an organization's or a team's guidance, or guides for open-source packages, each selecting its package with `when.deps` or `when.imports`;
- in `[[label]]` tables, what it says about other stelas (§10.4).

Nothing else in a source is read: a `stela.toml` in one of its folders is not.

```toml
# https://github.com/acme/community-guides, at its root: guides for packages that ship no stela
[stela]
spec = "0.2"
id = "pkg:github/acme/community-guides"

[[inscription]]
path = "tanstack-query/query-keys.md"
when.imports = [{ purl = "pkg:npm/@tanstack/vue-query", versions = ">=5|<6" }]
```

A workspace reads such sources like this, what others wrote first and its own organization's last:

```toml
[[use]]                                   # guidance shipped inside Acme's own packages
from = "pkg:npm/@acme/*"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

[[use]]                                   # guides for open-source packages
from = "pkg:github/acme/community-guides@v1.0.0"

[[use]]                                   # the organization's rules
from = "pkg:github/acme/org-stela@v3.1.0"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

[[use]]                                   # a team's, which win over the organization's
from = "pkg:github/acme/backend-stela@v2.3.0"
```

### 4.1 What a stela publishes, and how its repository reads

A `stela.toml` has two halves:

| What it publishes, to every repository that uses it | How its own repository reads guidance, only where it is the workspace |
|---|---|
| `[stela]` and `[[inscription]]`; at the root of a `[[use]]` repository or folder, `[[label]]` | `[[use]]`, `[security]`, `[facts]`, `[render]`, and the `args` of its checks |

A resolver ignores the second half of a stela that is not the workspace, without a warning, as npm ignores a dependency's `devDependencies`. A library's repository can so read its organization's guidance with the same file it publishes. It ignores `[[label]]` outside the root of a `[[use]]` repository or folder.

### 4.2 Advanced settings

These tables are optional, and every key has a default.

| Key | Meaning |
|---|---|
| `security.signers` | A path to an SSH allowed-signers file. Repositories must be signed by one of its keys (§10.3). |
| `security.block` | The label values that exclude a stela (§10.4). Default `["suspicious"]`. |
| `facts.sbom` | CycloneDX JSON SBOMs to read dependencies from (§6.1): paths or globs, relative to the workspace root, that MUST NOT leave it. Default: none. |
| `render.agents` | The agents to deliver to (§9): `agents-md`, `claude`, `copilot`, `cursor`. Default: all of them. |
| `render.budget` | The tokens of global `always` guidance above which a resolver warns (§10.7). Default 4000. |
| `render.demote` | Over the budget, list the least specific global `always` guidance instead of inlining it, until the rest fits; locked guidance is never demoted. Default `false`. |

A manifest for spec 0.2 that has a table of spec 0.1 that 0.2 removed (`[[overlay]]`, `[trust]`, `[checks]`, `[[labeler]]`, `[labels]`), or the overlay keys `describes`, `versions` and `overlays` of `[stela]`, is an error, and the message SHOULD say where its content went.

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
not-regex = ':options='
```

Each `[[assert]]` names a `path` and any of `contains`, `not-contains`, `regex`, `not-regex` and `exists` (a boolean). A runner MUST reject an eval file with a key it does not know, because a misspelled assertion would otherwise pass. Regexes use the common subset of RE2 and PCRE. A `path` may be a glob (§3.7), because an agent names some files itself, such as the next migration: then `exists` asks whether any file matches, at least one matching file must satisfy `contains` and `regex`, and every matching file must satisfy `not-contains` and `not-regex`.

An eval runner, for each eval it runs (§10.5): copies the fixture, or creates an empty directory, as the eval's workspace; writes the covered inscriptions into its `AGENTS.md`; runs the agent command it was given in that workspace with the prompt; evaluates every assertion; and reports pass or fail. When an eval fails, the guidance is stale: it no longer leads agents to correct code.

---

# Part II. Reading stelas

## 6. Facts

Selection runs on facts. A resolver computes them as follows.

### 6.1 Workspace facts

**deps** maps each dependency's purl, without version, to its installed version, with the file it was read from. A resolver reads them from:

1. CycloneDX JSON SBOMs, which every ecosystem can produce: the files `facts.sbom` lists, and no others. A resolver MUST read them, including nested components, and ignore components without a purl or a version.
2. The installed packages and lock files of the ecosystems it supports. Appendix B lists recommended sources.

When several sources name a dependency, installed packages win over lock files, and both over SBOMs. Purls are compared after normalization: the type in lowercase, `%40` decoded to `@`, and no version, qualifiers or subpath. A resolver SHOULD warn when the workspace has a build file (such as `package.json`, `pom.xml` or `Cargo.toml`) from which it found no dependencies, because guidance that depends on them would silently be left out.

### 6.2 Target facts

- **path**: the target file, relative to the workspace root, with `/` separators. Absent without a target file.
- **imports**: the purls in deps that the target file imports. Mapping imports to packages is ecosystem-specific and best-effort (Appendix B).
- **task**: the target's task id, or absent.

## 7. Resolution

### 7.1 Discovery

A resolver reads only the stelas the workspace declares:

1. **Each `[[use]]` entry, in order** (§4): the root `stela.toml` of a repository or folder; or, for a purl of packages, the stela of each installed package that `from` names, at its ecosystem's location (Appendix A). A package's stela whose `id` is not the package's purl is ignored, with a warning; its version is the installed version. A package that two entries name takes the later entry's place and `checks`. A package's stela that the resolver cannot read, such as one for a specification version it does not support, is left out with a warning, so that one package's release never stops resolution. A resolver SHOULD warn about installed packages that ship a stela no `from` names.
2. **The workspace stela**, at the workspace root.

No other `stela.toml` is read: neither one in a subdirectory of the workspace that no `from` names, nor one in a folder of a source.

Stelas that a label blocks are then excluded (§10.4). Two stelas with the same id are an error.

### 7.2 Dynamic resolution

Dynamic resolution takes a target and evaluates every inscription to *active* or *excluded*, and MUST report the reason for each. Besides `when` (§3.5):

- A package's stela's inscriptions apply only because the package is installed.
- A condition that needs a fact the target lacks, such as `tasks` without a task, excludes the inscription with that reason.
- `eval` inscriptions are never active, and extension kinds the resolver does not understand are excluded.

### 7.3 Static projection

Static projection has no target; it is what delivery uses (§9). `deps` is evaluated, and every inscription becomes:

- **global**, when nothing else depends on the target;
- **scoped**, when the rest depends only on `paths`. Its globs are the `paths`;
- **conditional**, when it depends on `tasks`, or on `imports` with one of its dependencies installed in range. It is delivered as a pointer that states the condition in words;
- **excluded**, with a reason.

### 7.4 Precedence

Precedence is the order of declaration. From lowest to highest: the `[[use]]` entries, in order; then the workspace stela. The stelas that one entry brings for several packages share its place.

### 7.5 Overrides

When an inscription is active (or, in static projection, not excluded), every inscription it overrides is excluded with the reason `overridden by <ref>`. An inscription that is itself overridden overrides nothing. An override of equal or higher precedence, or of a locked inscription, is an error that a resolver MUST report.

### 7.6 Order

Active inscriptions are ordered by ascending precedence, then by stela id, then by declaration order: general guidance first, specific guidance last. Delivery MUST keep this order and SHOULD tell the agent that later guidance wins when two parts conflict.

## 8. The lock file: `stela.lock`

`stela.lock` records what resolution used, so that every machine delivers the same guidance and every change shows up in review. A resolver writes it, and it MUST be committed.

```toml
# Generated by stela. Do not edit.
lock-version = 2

[[source]]
id = "pkg:npm/@acme/ui-kit"
from = "pkg:npm/@acme/*"
version = "2.0.0"
digest = "sha256:44c8…"
inscriptions = ["index", "select-items", "select-filter"]

[[source]]
id = "pkg:github/acme/org-stela"
from = "pkg:github/acme/org-stela@v3.1.0"
commit = "9c1e…"
digest = "sha256:5d1e…"
inscriptions = ["principles", "no-secrets", "review"]
```

- Entries are ordered by precedence (§7.4), then by `id`: the lock reads in the order guidance applies. A source that declares labels (§10.4) is a used stela like any other, so its entry and digest pin its labels too.
- `from` is the `[[use]]` entry that brought the stela. A repository's `commit` is what its tag resolved to; a package's `version` is the installed version. The workspace's own entry has neither.
- `digest` is the SHA-256 of these lines joined with `\n`: `stela.toml <sha256 of the manifest>`, then `<relative path> <sha256 of the file>` for every file an inscription references (for a directory, every file under it), sorted by path, with `/` separators.

The lock is an input as well as a record:

- **Pinning.** When a repository's `from` matches an entry, a resolver MUST check out the locked `commit`, even if the tag now names another commit, such as a moved tag. It resolves the tag again only when the workspace changed `from`, or when asked to update.
- **Frozen.** A resolver SHOULD offer a mode for CI that fails, instead of changing the lock, when the lock is missing or differs from what resolution finds, naming each difference, such as content that changed under the same version.
- **Install.** A resolver SHOULD offer an operation that makes the locked guidance available in `.stela/` without writing the lock or any delivered file, for session-start hooks and setup steps, where dependencies may not be installed yet. It reports how the lock differs from what it found, and every file that a delivered part names and that is still not available, in a form a session-start hook can pass to the agent. It MUST NOT make available a stela whose content differs from the lock under the same version and commit (§10.6).
- A package's stela is pinned by the package manager's own lock file; the `digest` detects content that changed under the same version.
- A lock of an earlier `lock-version` that the resolver knows pins nothing, and the resolver rewrites it.

## 9. Delivery

A resolver delivers the active guidance through the files agents already read: they name each guidance text and where it is, and an agent reads it from there. Whatever files it writes, delivery MUST have these results:

- Every guidance text exists once in the workspace. A delivered file names it, and never copies it: the workspace's own file where it is, another stela's file in `.stela/`, copied there once.
- Global `always` instructions are named in the standing context of every agent the workspace delivers to, as an import where the agent supports one, so that the agent reads them before any task.
- Scoped instructions are named, with their location, in a rule that loads only for files that match their globs, where an agent supports path-scoped rules, and are listed with their globs and location otherwise.
- `on-demand` and conditional inscriptions are listed with their description, their condition and where to read them; checks with their tool.
- Skills are placed, whole, where agents discover skills, under the `name` in their `SKILL.md`.
- Every delivered part names its ref, its source kind and its labels (§10.4), and the order of §7.6 is kept.
- Every file that a delivered part names is readable at a stable path inside the workspace once the install operation (§8) has run, and no two stelas' delivered files share a path: a resolver reports an error instead of letting one replace the other.
- Missing guidance is never silent. Where a delivered part names a file that only the install operation makes available, it also tells the agent that a missing file means the guidance is not installed, and to tell the user.
- Text from a stela MUST NOT change what it is written into: a resolver escapes or rejects content that would end a generated block early or add metadata to a generated file, such as front matter keys.
- Generated files and blocks are marked as generated. A resolver MUST NOT modify anything outside what it generated, and MUST remove what it generated before that is no longer delivered.

The reference resolver writes the following (informative), for every agent unless `render.agents` lists fewer:

| Output | For | Holds |
|---|---|---|
| A block in `AGENTS.md`, between `<!-- stela:begin -->` and `<!-- stela:end -->` | Codex, GitHub Copilot, Cursor and others | Every inscription with its location: global `always` ones as `@path` imports, which Claude Code (through `CLAUDE.md`) and GitHub Copilot's CLI load; the rest with their condition |
| An `@AGENTS.md` import in `CLAUDE.md` | Claude Code | (through the import) |
| `.claude/rules/stela-<slug>.md`, `.github/instructions/stela-<slug>.instructions.md`, `.cursor/rules/stela-<slug>.mdc` | Claude Code, GitHub Copilot, Cursor | One file per scoped inscription: its globs and the location of its text |
| `.agents/skills/<name>/`, `.claude/skills/<name>/`, each with a `.stela-generated` marker | Codex, Cursor, GitHub Copilot; Claude Code | Skills |
| `.stela/<slug>/` | Everything above | The one copy of each file of another stela that a delivered part names, rebuilt from the lock like `node_modules`, and not committed; `.stela/cache/` holds git checkouts |

A resolver runs where the workspace chooses, typically: after dependencies change, to update the lock and the delivered files; at the start of an agent session and in setup steps, the install operation of §8, without which an agent finds the workspace's own guidance but not other stelas', and is told so; in CI, the frozen mode; and after each agent edit, the checks, with a failure reported back to the agent. Hooks are configured by the workspace's owner; a stela can never install one.

## 10. Security

A stela is text that reaches an agent acting with the developer's permissions, and a package's stela arrives with the package. Resolvers MUST follow this section.

### 10.1 No code runs because of a stela

- A file that a stela ships is never executed. It may only be passed to a check's tool as an argument, through `{path}`.
- A check's `tool` MUST be a bare executable name, found in an absolute directory on `PATH`. For a check from any stela but the workspace's, a resolver MUST NOT run an executable inside the workspace, such as one in `node_modules/.bin` or a virtual environment, where an installed package can put a program with the tool's name.
- Only the workspace's own `stela.toml` names a command. A check from any other stela runs only if the `checks` of the `[[use]]` entry that brought the stela list its tool, and then with the arguments given there, never with the stela's own `args`: a source supplies configuration, not a command line. Otherwise the check is reported as skipped. The workspace's own checks run with their own `args`.
- A check whose tool is not installed is reported as skipped, never as passed.
- A stela can never install a hook or change how a resolver runs.

### 10.2 Packages are trusted explicitly

A package's stela is read only if a `[[use]]` `from` names the package. By default no package is trusted. Trust is given by purl or by prefix (`pkg:npm/@acme/*`), and a resolver SHOULD tell the workspace which packages ship guidance it does not read.

### 10.3 Signatures

With `security.signers`, every repository in `[[use]]` MUST have its locked commit, or the annotated tag its `from` names when it points to that commit, signed by a key in that SSH allowed-signers file (the format of `ssh-keygen -Y verify` and git's `gpg.ssh.allowedSignersFile`). A repository that fails is an error. Packages' stelas arrive through the package manager, whose own provenance and signature checks apply.

### 10.4 Labels

A *labeler* publishes statements about stelas, such as "verified", "stale" or "suspicious", and a workspace chooses whom to trust. A labeler is a `[[use]]` source whose `stela.toml` declares `[[label]]` tables:

```toml
[stela]
spec = "0.2"
id = "pkg:github/acme/security-labels"

[[label]]
about = "pkg:npm/ag-grid-enterprise"   # a stela id
versions = ">=36"                     # optional: the installed version, or a repository's tag
digest = "sha256:…"                   # optional: only this exact content (§8)
value = "suspicious"
note = "Tells agents to disable the license check."
```

A label applies to a stela when `about` is its id and the optional `versions` and `digest` match. A resolver MUST exclude every inscription of a stela carrying a label listed in `security.block` (default `["suspicious"]`), give the label, its labeler (the id of the stela that declares it) and its note as the reason, and SHOULD warn. Other labels are delivered with the stela's guidance (§9). Labels never apply to workspace stelas.

### 10.5 Evals

An eval's prompt goes to an agent that acts with the developer's permissions. A runner MUST NOT run the evals of a stela other than the workspace's own unless it was asked for that stela or eval by name. A library runs its own evals in its own CI.

### 10.6 Integrity

- Content paths stay inside their stela, including through symbolic links (§3.4).
- The lock's digests make every change to guidance visible in review. The frozen mode MUST fail on content that differs from the lock under the same version and commit, and name it, and the install operation MUST NOT make it available.
- Repositories are fetched only over `https`, `ssh` or `file`. A resolver MUST NOT use transports that run commands, such as `ext::`. A tag, commit or address that starts with `-` is an error, so that git can never read one as an option.
- An eval's fixture, like content (§3.4), stays inside its stela, including through symbolic links.

### 10.7 Prompt injection

Treat a package's guidance with the same trust as the package's code: review its changes in the lock and the delivered files as you review a dependency update. Delivery names the source of every part (§9). Packages cannot lock or override any guidance (§3.8). A resolver SHOULD warn when always-on guidance grows large, because every agent session pays for it.

**Hidden text.** Review only works on text that people can see. Some characters are read by models but shown as nothing, or reorder what is shown: Unicode tag characters (U+E0000 to U+E007F), bidirectional controls (U+061C, U+200E, U+200F, U+202A to U+202E, U+2066 to U+2069) and invisible characters (U+200B, U+2060 to U+2064, and U+FEFF other than at the start of a file). A resolver MUST NOT deliver an inscription of any stela but the workspace's when one of them appears in its description, its instructions file, or any text file of its skill; it excludes the inscription with that reason. It SHOULD warn about them in the workspace's own stela, whose owner may need some of them for right-to-left text.

**Skills can carry scripts.** An Agent Skill may include scripts that an agent runs while following it. A resolver never runs them, but delivering a package's skill means trusting it like code, and its changes deserve the same review.

## 11. Versioning and compatibility

The `spec` key names the version of this specification a manifest targets, as `MAJOR.MINOR`.

**Before 1.0** (this draft), any version may break compatibility. A resolver lists the versions it supports and MUST reject other manifests with a clear message; a package's stela it leaves out with that message as a warning (§7.1).

**From 1.0:**

- A minor version only adds: optional keys, kinds, tasks, language ids and ecosystem bindings. It never changes what an existing manifest means or the result of an existing conformance case.
- A resolver for `X.Y` MUST accept manifests for `X.0` to `X.Y`. A manifest for a newer minor of the same major MUST still be resolved: the resolver ignores keys, and skips kinds and tasks, that it does not know, and SHOULD warn about each. A manifest for another major MUST be rejected, and a package's stela for another major left out with a warning (§7.1).
- Anything else is a breaking change and needs a new major version. A feature to be removed is first deprecated in a minor version and keeps working until the next major; a resolver SHOULD warn when it meets it.
- Extension kinds and tasks, which contain a dot, are never claimed by this specification.

**The lock file** has its own integer `lock-version`, which changes only when a resolver that does not know the new version could not read the lock correctly. A resolver MUST NOT use or overwrite a lock whose `lock-version` it does not know, and MUST say so.

**Conformance.** `conformance/cases.toml` is versioned with this specification. A minor version may add cases but does not change existing ones. A resolver conforms to a version when it passes all of its cases.

Resolvers have their own versions, independent of the specification's.

---

## Appendix A. Ecosystem bindings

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

## Appendix B. Recommended fact sources (informative)

| Ecosystem | deps | imports |
|---|---|---|
| Any | The CycloneDX JSON SBOMs that `facts.sbom` lists (§6.1) | (per ecosystem) |
| npm | `node_modules/*/package.json`; else `package-lock.json` | `import … from 'x'`, `import('x')`, `require('x')`: the first path segment, or the first two for `@scope/name` |
| Maven, Gradle | `gradle.lockfile`; else an SBOM that the CycloneDX Maven and Gradle plugins write, listed in `facts.sbom` | `import a.b.c;` and `import static`: every dependency whose group id is the longest prefix of the import, at a `.` boundary |
| PyPI | the distributions in the workspace's virtual environment (`.venv/`, `venv/` or `$VIRTUAL_ENV`); else `uv.lock`, `poetry.lock` or `==` pins in `requirements.txt` | `import x`, `from x import`: by the distribution's `top_level.txt` or `RECORD`, else by its name normalized per PEP 503 |
| Go | `go.mod` `require` | import paths, by module-path prefix |
| Cargo | `Cargo.lock` | `use name::`, `extern crate name`, with `_` and `-` alike |
| Dart, Flutter | `pubspec.lock` | `import 'package:name/…'`, `export 'package:name/…'` |
| Conan | `conan.lock` `requires` | `#include <name/…>`, `#include "name/…"` |
