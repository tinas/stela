# Stela Protocol

**Version:** 0.1 (Draft)
**Status:** Work in progress. Breaking changes are expected before 1.0.
**Repository:** https://github.com/tinas/stela
**License:** Apache-2.0

The key words MUST, MUST NOT, REQUIRED, SHOULD, SHOULD NOT, MAY and OPTIONAL are to be interpreted as described in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174) when, and only when, they appear in all capitals.

---

## 1. Introduction

Coding agents need guidance. They need to know how to use a library correctly, what a team's conventions are, and how a repository is put together. Today that guidance is copied by hand into per-agent files such as `AGENTS.md`, `CLAUDE.md`, `.cursor/rules` and `.github/instructions`. It drifts away from the code it describes. It also differs between agent vendors and language ecosystems.

Stela is a protocol for:

1. **publishing** guidance next to the code it describes, in a small manifest called a *stela*;
2. **addressing** it with package identities ([purl](https://github.com/package-url/purl-spec)) that work in every ecosystem;
3. **selecting** it from facts about the workspace: dependencies, file path, language, imports and task;
4. **locking** it like any other dependency, in `stela.lock`;
5. **rendering** it into the formats agents already read;
6. **verifying** it with checks and evals.

> A stela (plural *stelae*) is a stone slab carved with text and set up where everyone can read it. Hammurabi's laws were published on one. The metaphor is the design: guidance that is public, fixed to a version, and placed where it applies.

### 1.1 Design goals

- **G1 Language-agnostic.** Nothing in the protocol depends on one language or package manager. Ecosystem-specific behaviour is limited to *fact extraction* (§4) and *bindings* (Appendix B).
- **G2 Vendor-neutral.** Stela does not ask agent vendors to adopt anything. Resolvers render into formats agents already read (§8).
- **G3 Wrap, don't replace.** Content stays in the formats people already write: Markdown, [Agent Skills](https://agentskills.io), and existing linters. A stela only describes it.
- **G4 Version-locked.** Guidance for a dependency is selected by the installed version of that dependency.
- **G5 Verifiable.** Guidance can carry evals that prove an agent does the right thing with it.
- **G6 Safe by default.** A dependency's stela can never cause code to be executed (§9, §11).

### 1.2 Non-goals

- Agent-to-agent communication. This is covered by protocols such as A2A.
- Tool invocation. This is covered by MCP.
- Long-term agent memory. A memory system can *publish into* Stela (see `ADOPTING.md`), but Stela is not a memory store.

---

## 2. Terminology

- **Stela.** A directory containing a manifest named `stela.toml` and the content files it references.
- **Inscription.** One unit of guidance declared in a stela. Examples: an instructions file, a skill, a check, an eval.
- **Ref.** The global name of an inscription: `<stela-id>#<inscription-id>`. Example: `pkg:npm/@acme/ui-kit#index`.
- **Workspace.** The repository an agent works in. Its root may contain a stela, the *workspace stela*.
- **Target.** The file the agent is working on, and/or the task it is doing. A target is optional (§5.5).
- **Facts.** Observable properties of the workspace and the target (§4).
- **Resolver.** A program that discovers stelae, evaluates them against facts, and produces the *active set* of inscriptions.
- **Source kind.** How a stela was reached. There are four kinds: `workspace`, `use`, `dependency` and `overlay` (§3.1).
- **Renderer.** The part of a resolver that writes the active set into agent-native files (§8).

---

## 3. The manifest: `stela.toml`

A manifest MUST be a [TOML 1.0](https://toml.io/en/v1.0.0) document named `stela.toml`. It MUST be encoded as UTF-8.

### 3.1 Where stelae come from

| Source kind | Where the manifest is | Typical owner |
|---|---|---|
| `workspace` | The workspace root, or any subdirectory of it (a *nested* stela) | The repository |
| `use` | A directory or git repository listed in the workspace stela's `[[use]]` | An organization or team |
| `dependency` | Inside an installed package, at the location defined by its ecosystem binding (Appendix B) | The library author |
| `overlay` | Inside an overlay collection listed in the workspace stela's `[[overlay]]` | A community or the organization, for packages that ship no stela |

### 3.2 `[stela]` table

| Key | Type | Required | Meaning |
|---|---|---|---|
| `spec` | string | yes | The Stela version the manifest targets. For this document: `"0.1"`. |
| `id` | string | yes, except overlays | A purl *without version* that names this stela. For a dependency stela, it MUST equal the package's own purl. |
| `version` | string | no | The stela's version. For a dependency stela, resolvers MUST use the installed package version instead. |
| `description` | string | no | Human-readable description. |
| `describes` | string | overlays only | The purl (without version) of the package this overlay speaks for. |
| `versions` | string | no (overlays) | Version constraints for `describes`, in the syntax of §5.3. Default `*`. |

An overlay's `id` defaults to its `describes` value. Overlays speak *for* a package. This means their refs (`pkg:npm/x#query-keys`) stay stable if the package later ships its own stela with the same inscription ids.

### 3.3 `[[use]]` (workspace stela only)

Each entry adds a stela of source kind `use`.

| Key | Type | Meaning |
|---|---|---|
| `path` | string | A directory containing `stela.toml`, relative to the workspace root. |
| `git` | string | A git URL. Requires `rev`. |
| `rev` | string | A tag or commit. A branch name SHOULD NOT be used. |

Exactly one of `path` or `git` MUST be present. In 0.1, `[[use]]` is honored only in the workspace root stela. A resolver MUST ignore `[[use]]` in any other stela and SHOULD warn about it.

### 3.4 `[[overlay]]` (workspace stela only)

Each entry adds an *overlay collection*. A collection is a directory tree in which every `stela.toml` with a `describes` key is an overlay stela. It takes the same `path`, or `git` with `rev`, keys as `[[use]]`. The RECOMMENDED layout is `<purl-type>/<namespace>/<name>/<major>/stela.toml`.

### 3.5 `[checks]` (workspace stela only)

| Key | Type | Meaning |
|---|---|---|
| `allow` | array of strings | Tool names that checks from `dependency` and `overlay` stelae may run (§9). |

### 3.6 `[render]` (workspace stela only)

| Key | Type | Meaning |
|---|---|---|
| `targets` | array of strings | Renderers to run (§8.2). Default `["agents-md"]`. |
| `vendor` | boolean | If true, `.stela/` is meant to be committed (§8.1). Default `false`. |

### 3.7 `[[inscription]]`

| Key | Type | Required | Meaning |
|---|---|---|---|
| `id` | string | yes | Matches `^[a-z0-9][a-z0-9-]*$` and is unique within the stela. |
| `kind` | string | yes | `instructions`, `skill`, `check`, `eval`, or an extension kind (§3.8). |
| `path` | string | yes | A path relative to the stela directory. It MUST NOT escape the stela directory. For `skill`, it names a directory containing `SKILL.md`. |
| `summary` | string | recommended | One line shown wherever the inscription is listed rather than inlined. |
| `load` | string | no | `always` or `on-demand`. Default `on-demand`. Ignored for `check` and `eval`. |
| `tokens` | integer | no | Estimated size in tokens. |
| `locked` | boolean | no | If true, no other inscription can override this one (§6.3). |
| `overrides` | array of refs | no | Inscriptions this one replaces (§6.2). |
| `when` | table | no | Selector (§5). |
| `tool` | string | checks | The executable to run (§9). |
| `args` | array of strings | checks | Arguments. The placeholders `{path}` and `{files}` are expanded (§9). |
| `covers` | array of ids | evals | The inscriptions in the same stela that this eval verifies (§10). |

`load` describes what reaches the agent's context:

- `always`: the content is placed in the agent's standing context. Placement is global, or path-scoped when the selector allows it.
- `on-demand`: only a pointer is placed: the summary, the condition and the location. The agent reads the content when it is relevant.

### 3.8 Kinds

| Kind | Content | Reaches the agent as |
|---|---|---|
| `instructions` | A Markdown file | Inline text or a pointer |
| `skill` | An [Agent Skills](https://agentskills.io) directory | A pointer to `SKILL.md` |
| `check` | A configuration file for a tool | Results of `stela check` (§9) |
| `eval` | An eval file (§10) | Nothing. Evals are run, not read. |

An extension kind MUST contain a dot and SHOULD be a reverse domain name (`com.example.graph-memory`). A resolver that does not understand a kind MUST skip those inscriptions and SHOULD warn.

### 3.9 Example

```toml
[stela]
spec = "0.1"
id = "pkg:npm/@acme/ui-kit"
description = "Usage guidance for Acme's Vue component library"

[[inscription]]
id = "index"
kind = "instructions"
path = "agents/index.md"
summary = "Component index and prop conventions"
load = "always"
when.paths = ["**/*.vue"]

[[inscription]]
id = "select-items"
kind = "check"
path = "agents/checks/select-items.yml"
summary = "MaSelect takes :items, not :options (2.0)"
tool = "semgrep"
args = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

[[inscription]]
id = "select-filter"
kind = "eval"
path = "agents/evals/select-filter.toml"
covers = ["index"]
```

---

## 4. Facts

Selection runs on facts. A resolver MUST compute the following facts.

### 4.1 Workspace facts

- **deps**: a map from purl (without version) to the installed version. Each entry has an *origin*, which is the file it was read from.

Resolvers obtain deps from lockfiles, installed-package directories or build tool output. Recommended sources are listed in Appendix C. A resolver MUST normalize purls before comparing them: type in lowercase, `%40` decoded to `@`, and no version, qualifiers or subpath.

### 4.2 Target facts

- **path**: the target file, relative to the workspace root, with `/` separators. Absent when there is no target file.
- **langs**: language ids of the target, from its file extension (Appendix A).
- **imports**: the set of purls (from `deps`) that the target file imports. Mapping an import statement to a purl is ecosystem-specific and best-effort. A resolver SHOULD document its heuristics.
- **task**: one of `feature`, `fix`, `refactor`, `test`, `review`, `upgrade`, `docs`, or an extension task containing a dot. Absent when unknown.

---

## 5. Selection

### 5.1 The `when` table

| Key | Type | Matches when |
|---|---|---|
| `paths` | array of globs | The target path matches any glob (§5.4). |
| `langs` | array of lang ids | The target langs intersect the list. |
| `tasks` | array of task ids | The target task is in the list. |
| `deps` | array | Any entry matches. An entry is either a purl string (the dependency is present in deps), or a table `{ purl, versions?, scope? }`. `versions` uses §5.3. `scope` is `"workspace"` (default: present in deps) or `"import"` (present in the target's imports). |
| `imported` | boolean | Only for `dependency` and `overlay` stelae. If true, the target imports the package the stela belongs to or describes. |

A `when` table matches when **every key present** matches: AND across keys, OR within a key. An absent or empty `when` always matches.

### 5.2 Implicit conditions

- A `dependency` stela is only discovered for an installed package. Its inscriptions therefore carry the implicit condition that the package is present.
- An `overlay` stela applies only when `describes` is present in deps **and** the installed version satisfies `versions`. If the package ships its own stela, overlays for that package MUST be ignored.
- A nested `workspace` stela in directory `D` applies only to targets under `D`. Its `paths` globs are relative to `D`.

### 5.3 Version constraints

Constraints use the comparator syntax of the purl project's [vers](https://github.com/package-url/purl-spec/blob/main/VERSION-RANGE-SPEC.rst) specification, without the `vers:<scheme>/` prefix. The versioning scheme is implied by the purl type.

- Constraints are separated by `|`. Each is a comparator (`=`, `!=`, `<`, `<=`, `>`, `>=`) followed by a version. A bare `*` matches every version.
- Containment follows the vers algorithm: `>=5|<6` contains `5.62.0`, and `<2|>=3` excludes `2.4.0`.
- Implementations MUST at least support semver-like versions (numeric dotted release with an optional pre-release suffix). Missing release components compare as zero, so `5` equals `5.0.0`.

### 5.4 Globs

Globs are matched against the whole target path.

- `**` matches any number of path segments, including none.
- `*` matches any characters except `/`.
- `?` matches one character except `/`.
- `{a,b}` matches either alternative.
- A glob that contains no `/` is treated as `**/<glob>`.

### 5.5 Dynamic resolution and static projection

A resolver supports two modes.

- **Dynamic resolution** takes a target (path and/or task). Every condition is evaluated. Each inscription is either *active* or *excluded*, and the reason MUST be reported. If a condition needs a fact the target does not provide, the inscription is excluded with that reason. For example, `tasks` without a task.
- **Static projection** has no target and is used for rendering (§8). Conditions on `deps` with `scope = "workspace"` are evaluated. Each remaining inscription becomes one of:
  - **global**: no target-dependent conditions;
  - **scoped**: only `paths` and/or `langs` conditions. These are rendered as globs (Appendix A maps langs to globs);
  - **conditional**: depends on `tasks`, `imported` or `scope = "import"`. These are rendered as a pointer that states the condition in words;
  - **excluded**: with a reason.

`eval` inscriptions are never active. They are used only by eval runners (§10).

---

## 6. Precedence and overrides

### 6.1 Precedence

Each stela has a precedence. A higher precedence is more specific. From lowest to highest:

1. `overlay`
2. `dependency`
3. `use`, in the order listed (a later entry is higher)
4. the workspace root stela
5. nested workspace stelae (deeper is higher)

### 6.2 Overrides

An inscription may list refs in `overrides`. When it is active, each listed inscription becomes excluded with the reason `overridden by <ref>`. An inscription MUST NOT override one of equal or higher precedence. A resolver MUST report this as an error.

### 6.3 Locked inscriptions

`locked = true` is honored only in `workspace` and `use` stelae. In `dependency` and `overlay` stelae a resolver MUST ignore it and SHOULD warn. Overriding a locked inscription is an error.

### 6.4 Order of the active set

The active set is ordered by ascending precedence, then by declaration order. This puts general guidance first and specific guidance last. Renderers MUST preserve this order and SHOULD tell the agent that later sections take precedence when they conflict.

---

## 7. The lock file: `stela.lock`

`stela.lock` records exactly what resolution used, so that every machine gets the same guidance and every change shows up in code review. It is written by the resolver and MUST be committed. Its role is that of `package-lock.json` or `Cargo.lock`: `stela.toml` says what a workspace wants, `stela.lock` says what it got, and `.stela/` holds the copy (§8.1).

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

[[stela]]
id = "pkg:npm/@acme/ui-kit"
version = "2.0.0"
source = "dependency"
origin = "node_modules/@acme/ui-kit"
digest = "sha256:9f2c…"
inscriptions = ["index", "select-items", "select-filter"]
```

- Entries are ordered by precedence (§6.1), then by `id`.
- For a stela fetched with git, `git` is the URL, `rev` is the `rev` the workspace asked for, and `commit` is the commit it resolved to.
- `digest` is the SHA-256 of the following lines joined with `\n`: first `stela.toml <sha256-of-manifest-bytes>`, then one `<relative-path> <sha256-of-file-bytes>` for each file referenced by an inscription. For a directory, this means every file under it. All entries are sorted by relative path, using `/` separators.
- `origin` is informational.
- The lock describes the *inputs* to resolution. It does not describe per-target results, because those depend on the target.

The lock is an input, not only a record:

- **Pinning.** When a git source's `git` and `rev` match an entry in the lock, a resolver MUST check out the locked `commit`, even if `rev` now names another commit (for example, a tag that was moved). It re-resolves `rev` only when the workspace changed `rev`, or when asked to update.
- **Update.** A resolver SHOULD offer an operation that re-resolves every git `rev` and rewrites the lock.
- **Frozen.** A resolver SHOULD offer a mode for CI that fails, instead of changing `stela.lock`, when the lock is missing or differs from what resolution produces. A different `digest` under the same version means the content changed, and fails the same way.
- Dependency stelae are pinned by the package manager's own lock file; the `digest` still detects content that changed under the same version.

---

## 8. Rendering

### 8.1 Materialization

Renderers MUST make every referenced content file readable at a stable path inside the workspace. Workspace stelae are referenced in place. Every other stela is copied into `.stela/<slug>/`, where `<slug>` is the stela id with each run of characters outside `[A-Za-z0-9]` replaced by `-`. `.stela/` is a materialized copy, like `node_modules`: by default it is not committed, and a resolver rebuilds it from `stela.lock`. Renderers MUST write a `.stela/.gitignore` that ignores everything. A workspace that sets `[render] vendor = true` commits `.stela/` instead, except `.stela/cache/`, so that people and agents who never run a resolver still find every referenced file; the renderer then ignores only `cache/`. Generated agent files (§8.2) are committed in both cases. They reference `.stela/` the way source code references installed packages.

### 8.2 Targets

Renderers write into the files agents already read. Every generated file or block MUST be marked as generated. A renderer MUST NOT modify content outside its own generated regions.

| Target | Output | Global `always` | Scoped `always` | `on-demand`, conditional, checks |
|---|---|---|---|---|
| `agents-md` | A block in `AGENTS.md` between `<!-- stela:begin -->` and `<!-- stela:end -->` | Inlined | Listed with its globs and location | Listed with summary, condition and location |
| `claude` | `.claude/rules/stela-<slug>.md` with `paths` front matter, and an `@AGENTS.md` import in `CLAUDE.md` when it has none | (via the import) | One file per inscription | (via the import) |
| `copilot` | `.github/instructions/stela-<slug>.instructions.md` with `applyTo` | (via `AGENTS.md`) | One file per inscription | (via `AGENTS.md`) |
| `cursor` | `.cursor/rules/stela-<slug>.mdc` with `globs` | (via `AGENTS.md`) | One file per inscription | (via `AGENTS.md`) |

When rendering, a renderer MUST delete the generated files it previously produced that are no longer part of the output. It identifies them by their `stela-` prefix and generated marker.

### 8.3 Running the resolver (informative)

Agents consume Stela by reading the files above; they do not need to run a resolver. Always-on guidance is inlined in committed files, so it reaches every agent from a plain clone. Content that is only linked lives in `.stela/` and needs a sync in that environment, as installed packages need an install. The resolver runs where a workspace chooses: after dependency installation, at the start of an agent session, in a cloud agent's setup step, and in CI, where the frozen mode (§7) fails on a stale lock. A resolver SHOULD offer a quiet sync for session-start hooks, and a check mode that reads the edited file from an agent's hook payload on standard input and exits with status 2 when a check fails (the status Claude Code reports back to the agent). Hooks are configured by the workspace owner only; a stela can never install one (§9).

---

## 9. Checks

A `check` inscription declares a tool run, not code. When a check is run:

- `tool` MUST be a bare executable name looked up on `PATH`. It MUST NOT contain a path separator.
- A file shipped in a stela MUST NOT be executed. Such a file may only be passed to the tool as an argument through `{path}`.
- Checks from `dependency` and `overlay` stelae MUST NOT run unless `tool` is listed in the workspace's `[checks] allow`. When a check is not allowed, the resolver reports it as skipped.
- `{path}` expands to the absolute path of the inscription's file. `{files}` expands to the target files, one argument each.
- The tool SHOULD write [SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) to standard output. A result at level `error` fails the check.
- If the tool is not installed, the check is reported as skipped. It is not reported as passed.

---

## 10. Evals

An `eval` inscription points to an eval file. Evals let an author show that an agent does the right thing when given the covered inscriptions. The eval file format:

```toml
[eval]
task = "feature"
fixture = "fixture"        # optional: directory, relative to this file, copied as the starting workspace
prompt = """
In src/Filters.vue, add a status filter with MaSelect offering Active, Paused and Archived.
"""

[[assert]]
path = "src/Filters.vue"
contains = "MaSelect"

[[assert]]
path = "src/Filters.vue"
regex = ':items='

[[assert]]
path = "src/Filters.vue"
not_regex = ':options='
```

An eval runner MUST, for each eval:

1. copy the fixture (or create an empty directory) as the eval workspace;
2. write the covered inscriptions into `AGENTS.md` in that workspace, rendered as for `agents-md`;
3. run the agent command in that workspace with the prompt;
4. evaluate every `[[assert]]`. Each one names a `path` and any of `contains`, `not_contains`, `regex`, `not_regex` and `exists` (boolean). Regexes use the common subset of RE2 and PCRE;
5. report pass or fail per eval.

The agent command is supplied by whoever runs the evals. A library author can run evals in CI on every release. When an eval fails, the guidance is *stale*: it no longer leads agents to correct code.

---

## 11. Security considerations

- **Prompt injection.** Inscription content is text that will be placed in an agent's context. Treat a dependency's stela with the same trust as the dependency's code. Renderers MUST label every rendered section with its ref and source kind so that users and agents can see where the text came from.
- **No execution from dependencies.** §9 ensures that installing a package never causes code to run through Stela. This differs from package-manager install scripts on purpose.
- **Precedence as policy.** Overlays have the lowest precedence. Dependencies cannot lock inscriptions. Organization policy that must not be overridden belongs in a `use` stela with `locked = true`.
- **Pinning.** `stela.lock` digests let reviewers see when guidance changed. A resolver SHOULD offer a mode that fails when resolved digests differ from the lock (for CI).
- **Path traversal.** A resolver MUST reject inscription paths that resolve outside the stela directory, including through symbolic links.
- **Size.** A resolver SHOULD warn when the global `always` content of the active set is very large. Global inline content is paid for in every agent session.

---

## 12. Versioning of this specification

The `spec` key names the specification version a manifest targets. Before 1.0, minor versions MAY break compatibility. Resolvers MUST reject manifests whose `spec` they do not support, with a clear message.

---

## Appendix A. Language registry

| Lang id | Extensions |
|---|---|
| `c` | `.c`, `.h` |
| `cpp` | `.cc`, `.cpp`, `.cxx`, `.hh`, `.hpp`, `.hxx` |
| `csharp` | `.cs` |
| `css` | `.css`, `.scss`, `.sass`, `.less` |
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
| `swift` | `.swift` |
| `ts` | `.ts`, `.mts`, `.cts`, `.tsx` |
| `vue` | `.vue` |
| `svelte` | `.svelte` |
| `yaml` | `.yml`, `.yaml` |

A `.vue` or `.svelte` file has both its own lang and `ts`. Additions to this table are made by pull request to this specification.

## Appendix B. Ecosystem bindings

Where a package ships its stela:

| Ecosystem | purl type | Location in the installed package |
|---|---|---|
| npm | `npm` | `stela.toml` at the package root. It and its content must be included in the published files. |
| Maven / Gradle | `maven` | `META-INF/stela/stela.toml` inside the main jar. Content paths are relative to `META-INF/stela/`. |
| Cargo | `cargo` | `stela.toml` at the crate root (include it in the published crate). |
| Go | `golang` | `stela.toml` at the module root. |
| PyPI | `pypi` | Not defined in 0.1. |
| Conan | `conan` | `stela.toml` in the package folder. |

## Appendix C. Recommended fact sources

| Ecosystem | deps | imports (heuristic) |
|---|---|---|
| npm | `node_modules/*/package.json`, `package-lock.json` | `import … from 'x'`, `require('x')`, `import('x')`; the package name is the first segment, or the first two for `@scope/name` |
| Maven / Gradle | `gradle.lockfile` (`group:artifact:version=…`) | `import a.b.c;` matched to the dependency whose groupId is the longest prefix |
| Cargo | `Cargo.lock` | `use name::` and `extern crate name`, with `_` and `-` equivalent |
| Go | `go.mod` `require` | Import paths matched by module-path prefix |
| PyPI | `uv.lock`, `poetry.lock`, pinned `requirements.txt` | `import x` and `from x import`, with names normalized per PEP 503 |
| Conan | `conan.lock` `requires` | `#include <name/…>` |
