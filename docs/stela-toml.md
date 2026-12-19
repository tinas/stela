# `stela.toml` reference

Every stela has one `stela.toml`: a library in its package, an organization or team in its own repository, and every repository that uses Stela at its root. This page describes each table and key: what it is for, how to write it, and what happens when you leave it out. [SPEC.md](../SPEC.md) is the normative text (§3 and §4, and §10 for security). If this page and the specification disagree, the specification wins, and an issue is welcome.

Editors with TOML support (Even Better TOML, Taplo, Tombi) complete and check `stela.toml`, and show these descriptions on hover, when its first line points to the schema for its `spec`:

```toml
#:schema https://raw.githubusercontent.com/tinas/stela/main/schema/0.2/stela.schema.json
```

Each spec version has its own schema at a URL that never changes, so a manifest is checked against the version it is written for, not the latest one:

| `spec` | `#:schema` URL |
|---|---|
| `"0.2"` | `https://raw.githubusercontent.com/tinas/stela/main/schema/0.2/stela.schema.json` |
| `"0.1"` | `https://raw.githubusercontent.com/tinas/stela/main/schema/0.1/stela.schema.json`, or `…/schema/stela.schema.json`, the URL 0.1.0 documented |

When you change `spec`, change this line with it. Without the line, an editor cannot tell which schema a `stela.toml` follows, and shows nothing. In VS Code, Even Better TOML (version 0.21) shows the description of a key inside `[[guide]]`, `[[use]]` and the other `[[…]]` tables when you hover its value, not its name; elsewhere, hovering the name works.

`stela validate <dir>` loads a manifest the way a resolver will, and reports the first problem.

**How this page names keys.** A key inside a table is written with a dot, `render.agents`, which is also valid TOML: `render.agents = ["claude"]` at the top of the file is the same as `agents = ["claude"]` under `[render]`. A key of a table that repeats, such as `[[use]]`, is named with its table: "`from` in `[[use]]`".

## Three tables

| Table | Where | What it says |
|---|---|---|
| [`[stela]`](#stela) | every stela | **Who** the stela is: its id and the spec version |
| [`[[guide]]`](#guide) | every stela | **What** it knows: one unit of guidance each, and where it applies |
| [`[[use]]`](#use) | a repository's own `stela.toml` | **Whose** guidance the repository reads, in order: shared stelas, community guides, installed packages |

Most stelas need nothing else. A library's is two tables:

```toml
[stela]
spec = "0.2"
id = "pkg:npm/@acme/ui-kit"

[[guide]]
path = "agents/index.md"
when.paths = ["**/*.vue"]
```

A repository's adds whose guidance it reads, and the notes that are about it alone:

```toml
[stela]
spec = "0.2"
id = "pkg:github/acme/campaign-dashboard"

[[use]]                                   # guidance shipped inside Acme's own packages
from = "pkg:npm/@acme/*"

[[use]]                                   # the organization's rules: declared later, so they win a conflict
from = "pkg:github/acme/org-stela@v3.1.0"

[[guide]]                           # a note about this repository: last of all, so it wins
path = "docs/agents/module-architecture.md"
when.paths = ["src/modules/**"]
```

Nothing is read unless it is declared, and what is declared later wins, as in CSS. The rest is optional and has defaults: [advanced settings](#advanced-settings) for security, dependency facts and output, and a few [advanced guide keys](#advanced-guide-keys).

---

## `[stela]`

Who the stela is. Required in every `stela.toml`.

| Key | Type | Required | What it is for |
|---|---|---|---|
| `spec` | string | yes | The specification version the manifest is written for. Write `"0.2"`. |
| `id` | purl | yes | The stela's name. Every guide is addressed as `<id>#<guide id>`. |
| `description` | string | no | One line for people reading the manifest. It is not delivered to agents. |

**`spec`.** A resolver rejects a manifest for a version it does not support, with a message that names the versions it does, instead of guessing. Each stela carries its own `spec`, so the stelas a repository reads may differ. A package's stela that the resolver cannot read is left out with a warning, and the rest resolves: one library's release never breaks your `stela sync`.

**`id`.** A [package URL](https://github.com/package-url/purl-spec) without a version. The `id` appears in every ref (`pkg:npm/@acme/ui-kit#index`), and refs are how overrides, labels, `stela eval --only` and `stela.lock` name guidance, so treat it as stable:

| The stela belongs to | Its `id` |
|---|---|
| a library | the package's own purl: `pkg:npm/@acme/ui-kit`, `pkg:maven/com.acme/billing-client`, `pkg:pypi/acme-billing`, `pkg:cargo/acme-billing`, `pkg:golang/github.com/acme/billing`, `pkg:pub/acme_billing`. It must match: a resolver ignores a package's stela whose `id` is not the package's purl. |
| a repository | the repository: `pkg:github/acme/campaign-dashboard` (or `pkg:gitlab/…`, `pkg:bitbucket/…`) |
| an organization or team stela | the repository it lives in, `pkg:github/acme/org-stela`: the purl that `from` in `[[use]]` names it by, without the tag. Anything else is an error. |
| a guide for packages that ship none | the repository it lives in, `pkg:github/acme/community-guides`: an ordinary stela |

Two stelas with the same `id` in one workspace are an error.

**No version key.** A stela's version is never written in its own manifest, so it cannot disagree with what is read. An organization's or team's stela is at the tag that `from` names (`pkg:github/acme/org-stela@v3.1.0`), and a library's at the installed version of its package. That version is shown next to every part the stela delivers (`use v3.1.0`, `package 2.0.0`), and matched by a label's `versions`.

**Guides for packages that ship no stela.** Write them as an ordinary stela, in your organization's repository or a community one. Each guide says which package, and which versions of it, it is about: `when.imports = [{ purl = "pkg:npm/@tanstack/vue-query", versions = ">=5|<6" }]`. When the package starts shipping its own stela, narrow `versions` or remove the guide: nothing is replaced behind your back.

---

## `[[guide]]`

Each `[[guide]]` is one unit of guidance: a Markdown file, a skill, a check or an eval, and where it applies. Keep each to one subject, so that it can apply exactly where that subject does ([writing guidance](writing-guidance.md#2-one-guide-one-idea)). Only `path` is required:

| Key | Type | Default | What it is for |
|---|---|---|---|
| [`path`](#path) | string | required | The content, relative to the stela |
| [`when`](#when-where-an-guide-applies) | table | applies everywhere | Where it applies |
| [`description`](#description) | string | the `id` | One line an agent decides from |
| [`load`](#load) | `"always"`, `"on-demand"` | `"always"` | Read it before starting, or when relevant |
| [`id`](#id) | string | the file name | Its name in this stela |
| [`kind`](#kind) | string | `instructions`, or `skill` for a directory | What the content is: `instructions`, `skill`, `check` or `eval` |

### `path`

Relative to the directory that holds `stela.toml`: in a jar, `META-INF/stela/`; in a Python wheel, the import package. The path must exist, and must stay inside the stela, also through symbolic links; a manifest that breaks either rule is rejected. Content that already exists stays where it is: point to it instead of moving it.

```toml
path = "docs/agents/api-errors.md"   # instructions: a Markdown file
path = "skills/integration-test"     # a skill: a directory with SKILL.md
```

### `when`: where a guide applies

A table of conditions, written as `when.paths = […]`. All keys that are present must match (AND); within one key, any value may match (OR). A missing `when` always matches. Each key matches one fact about the workspace or the file:

| Key | Matches when | Example |
|---|---|---|
| `paths` | the file's path matches one of these [globs](#globs) | `["**/db/migration/**"]` |
| `deps` | the workspace has one of these dependencies installed | `["pkg:maven/org.flywaydb/flyway-core"]` |
| `imports` | the file imports one of these dependencies | `["pkg:npm/@tanstack/vue-query"]` |
| `tasks` | the agent's task is one of these | `["review"]` |

**`paths`.** Globs, always relative to the workspace root, whichever stela they are written in. They become the patterns of the path-scoped rule files that Claude Code, Copilot and Cursor load. A glob without `/` matches at any depth: `*.sql` is `**/*.sql`. To scope by language, name its files: `["**/*.java", "**/*.kt", "**/*.kts"]`.

**`deps` and `imports`.** Each entry is a purl without a version, which matches at any installed version, or a table that narrows the version:

```toml
when.deps = ["pkg:maven/org.flywaydb/flyway-core"]                 # the build uses Flyway
when.deps = [{ purl = "pkg:npm/@acme/ui-kit", versions = ">=2" }]  # ui-kit 2.0 or newer is installed
when.imports = ["pkg:npm/@tanstack/vue-query"]                     # this file imports it
```

A version in the purl itself, such as `pkg:npm/vue@3.5.0`, is an error: put it in `versions`. `imports` is often right for a library guide, in the library's own stela or in a guide someone else writes for it: it matters where the library is used, not everywhere it is installed. Stela reads dependencies from installed packages, lock files and SBOMs, never from build files ([ecosystems](ecosystems.md)).

**`tasks`.** `feature`, `fix`, `refactor`, `test`, `review`, `upgrade`, `docs`, or an extension task that contains a dot. A file cannot know the agent's task, so task-specific guidance reaches agents as a pointer, "When the task is review: …", and `stela resolve <file> --task review` shows it.

### `description`

One line that says what the guidance is about, written so that an agent can decide from it alone whether to read the rest. It is shown wherever the guide is listed, and becomes the description of Cursor rules. Without it, the `id` is shown. A line break is an error, because the description is written into generated files.

```toml
description = "Flyway migrations are append-only"   # good: says the rule
description = "Database notes"                      # weak: the agent has to open it to know
```

### `load`

For `instructions` only.

- **`"always"`**, the default, puts the text itself in the agent's context: in every session, or, with `when.paths`, only for matching files. This is how agents' own rule files behave.
- **`"on-demand"`** puts a pointer instead: the description, the condition, and where to read the rest. Use it for reference material that matters for some tasks.

`when.tasks` and `when.imports` always make a pointer, whatever `load` says: an agent cannot tell its task, or a file's imports, from the file's path. Always-on text without `when.paths` is the most expensive kind of guidance: every agent session pays for it, in every file. Keep it short; [`render.budget`](#render) warns when it grows. [Where guidance goes](#where-guidance-goes) shows how `load` and `when` combine.

### `id`

Defaults to the name of the file or directory, without extensions, in lower case: `docs/agents/api-errors.md` is `api-errors`, `skills/integration-test` is `integration-test`. Write `id` yourself when two files have the same name, or once others refer to it: the id is part of the ref (`pkg:npm/@acme/ui-kit#index`) and of the names of generated files, and renaming the file would change it. An id is lower-case letters, digits and hyphens. A stela that guides several packages names ids after them, such as `tanstack-query-keys`.

### `kind`

Defaults to `skill` when `path` is a directory, and to `instructions` otherwise. Write it for checks and evals.

| Kind | `path` points to | How it reaches agents |
|---|---|---|
| `instructions` | A Markdown file | A pointer to it, or an import, depending on [`load`](#load) |
| `skill` | A directory with a `SKILL.md`, in the [Agent Skills](https://agentskills.io) format | Copied to the folders where agents discover skills, and listed |
| `check` | A configuration file for [`tool`](#tool-and-args-checks) | Not read by agents: run after edits and in CI, and its findings go back to the agent |
| `eval` | An [eval file](#eval-files) | Never delivered: run by `stela eval`, to test the guides it [`covers`](#covers-evals) |

A kind that contains a dot is an extension kind, such as `com.example.graph-memory`: a resolver that does not know it skips those guides, with a warning. Any other kind is an error.

### Where guidance goes

How `load` and `when` decide where the reference resolver writes a guide:

| The guide | Becomes | Written to |
|---|---|---|
| no `when` | global | An `@path` import in `AGENTS.md`, which every agent reads: read before any task |
| `when` with only `paths` | scoped | A rule file per agent that loads only for matching files and names the file to read first; listed in `AGENTS.md` |
| `load = "on-demand"`, no `when` | global | A pointer in `AGENTS.md`, under "Read when relevant" |
| `load = "on-demand"`, only `paths` | scoped | Rule files that point to it; listed in `AGENTS.md` |
| `when` with `tasks` or `imports` | conditional | A pointer that states the condition: "When the task is review: …" |
| `when.deps` or `when.imports` that the workspace does not have installed | excluded | Nowhere; `stela resolve` says why |
| `kind = "skill"` | | Copied to the skill folders of the agents in [`render.agents`](#render), and listed |
| `kind = "check"` | | Listed under "Checks" in `AGENTS.md`; run by `stela check` |
| `kind = "eval"` | | Nowhere; run by `stela eval` |

Nothing is copied into the generated files: they name each guide and where it is. A repository's own file is named where it is; another stela's file is copied once into `.stela/`, which is not committed, and which `stela install` rebuilds. Run `stela resolve <file>` to see what applies to one file and why, and `stela sync` to write it.

### Advanced guide keys

| Key | Type | Default | What it is for |
|---|---|---|---|
| [`tool`, `args`](#tool-and-args-checks) | string, array | checks only | The linter a check runs, and how |
| [`covers`](#covers-evals) | array of ids | evals only | The guides an eval tests |
| [`overrides`](#overrides) | array of refs | none | Guides declared before it that it replaces |
| [`locked`](#locked) | boolean | `false` | Whether anything declared after it may override it |

#### `tool` and `args` (checks)

`tool` is the executable a check runs: a bare name without a path, looked up in the absolute directories on `PATH`. `args` are its arguments, where `{path}` stands for the absolute path of the check's configuration file and `{files}` for the files being checked, one argument each. The tool should write [SARIF](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) to standard output; a result at level `error` fails the check. `tool` and `args` on another kind are an error.

```toml
[[guide]]
kind = "check"
path = "checks/transactional-private.yml"
description = "@Transactional on a private method has no effect"
tool = "semgrep"
args = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]
when.paths = ["**/*.java"]
```

Only the workspace's own `stela.toml` names a command. `args` apply where the stela is the workspace: in a library's own repository, or an organization's. Where another repository uses the stela, as a package, or an organization's or team's stela, its `args` are ignored: the check runs only if the [`[[use]]` entry](#use) that brought it lists its tool in `checks`, with the arguments given there, and never with a program found inside the workspace. A source supplies configuration, not a command line.

#### `covers` (evals)

The ids of guides in the same stela that an eval tests. Required for evals, and an error on another kind. The eval runner writes those guides into the eval's workspace before it runs the agent, and a failing eval names them, so their owner knows what went stale.

#### `overrides`

The refs of guides that this one replaces. While this guide applies, each of them is excluded, with the reason "overridden by" and this guide's ref.

```toml
overrides = ["pkg:maven/org.springframework.boot/spring-boot#patterns"]
```

You can only override what was declared before it. Precedence is the order of declaration, from lowest to highest: the `[[use]]` entries in order, then the workspace's own stela. So a team stela listed after the community guides can replace one of them, and the repository can replace anything. Overriding a guide declared at the same place or later, or a [locked](#locked) one, is an error. In a package's stela, `overrides` is ignored: a package only adds guidance. Without `overrides`, conflicting guidance is all delivered, from general to specific, and agents are told that the later part wins.

#### `locked`

`locked = true` means nothing declared after this guide may override it. It is honored in the workspace's stela and in the stelas that `from` in `[[use]]` names as a repository or folder, which is where organization policy lives, and ignored in packages. Use it for rules no repository may replace, such as the organization's check for committed credentials.

---

## `[[use]]`

Whose guidance a repository reads, besides its own, in order. Only the repository's own `stela.toml` lists sources, so everything a repository reads, and everything it trusts, is in one file. Each entry has one key, `from`, which names one source:

```toml
[[use]]                                        # installed packages that ship their own guidance
from = "pkg:npm/@acme/*"

[[use]]                                        # a git repository, at a tag
from = "pkg:github/acme/org-stela@v3.1.0"

[[use]]                                        # a folder of this repository, or a sibling one
from = "./packages/web"
```

| `from` | Names |
|---|---|
| A repository's purl with a tag or commit after `@`: `pkg:github/acme/org-stela@v3.1.0` | That git repository, at that tag or commit. |
| A package's purl without a version, or a prefix ending in `*`: `pkg:npm/@acme/ui-kit`, `pkg:npm/@acme/*` | The stelas inside these installed packages, at the installed versions. |
| A folder, starting with `./` or `../`: `./packages/web`, `../shared/frontend-stela` | That folder, relative to the workspace root. |

| Key | What it is for |
|---|---|
| `from` | (required) The source, as above. |
| `checks` | The tools that checks from this entry's stelas may run, with their arguments ([below](#checks-what-another-stelas-check-may-run)). |

Like a GitHub workflow's `uses:`, which needs an `action.yml` in the repository it names, every repository or folder you `use` has a `stela.toml` at its root that declares what it provides ([below](#what-a-source-provides-its-own-stelatoml)). Without one, it is an error.

**Repositories.** The address comes from the purl: `pkg:github/<org>/<repo>` is `https://github.com/<org>/<repo>`, and `pkg:gitlab/…` and `pkg:bitbucket/…` are on gitlab.com and bitbucket.org. For another host, add the purl qualifier `repository_url`; for any address, `vcs_url`, which a `pkg:generic` purl needs:

```toml
from = "pkg:gitlab/acme/org-stela@v3.1.0?repository_url=https://gitlab.acme.internal"
from = "pkg:generic/org-stela@v3.1.0?vcs_url=git+ssh://git@git.acme.internal/org-stela.git"
```

Only `https`, `ssh` and `file` are used. Signing in, or reaching `https` addresses over `ssh`, is git's own configuration (`git config url."git@github.com:".insteadOf "https://github.com/"`), not the manifest's. Whatever the tag names, `stela.lock` pins the commit it resolved to, so a moved tag changes nothing until `stela update`. A tag says better than a branch what you reviewed.

**Order.** A later entry wins a conflict, as a later stylesheet does. Put what others wrote first and what your own organization wrote after it: packages and community guides, then the organization, then teams. The repository's own guides come after every entry.

**Packages.** By default no package's guidance is read, and `stela sync` names the packages that ship guidance you left out. Name your own scopes and add others one by one: a pattern like `pkg:npm/*` trusts every package you install. Write one entry per pattern; the packages one entry names share its place, ordered by id, and a package that two entries name takes the later one's place and `checks`.

**Folders and monorepos.** In a monorepo, each package that has its own guidance is a folder you `use`: `from = "./packages/web"`. Its `stela.toml` is read like any other source, and its globs are relative to the workspace root, so it writes `when.paths = ["packages/web/**"]`. A `stela.toml` that no `from` names is never read, wherever it sits.

**A used stela reads nothing itself.** A used stela's own `[[use]]`, `[security]`, `[facts]` and `[render]`, and the `args` of its checks, are how its own repository reads guidance. Where another repository uses it, they are ignored, without a warning, as npm ignores a dependency's `devDependencies`. So one `stela.toml` serves a library both as what it publishes and as how its own repository reads its organization's guidance.

### What a source provides: its own `stela.toml`

A shared source's `stela.toml` is a stela like any other, with an `id`, and it declares everything the source provides. Nothing else in the source is read.

- **Guidance**, in its own `[[guide]]` tables: an organization's or a team's rules, or guides for open-source packages, each selecting its package with `when.imports` or `when.deps`.
- **Labels**, in `[[label]]` tables: what this source says about other stelas, such as a security team's verdicts. A stela carrying a label listed in [`security.block`](#security) is left out, with the label's note as the reason.

A `stela.toml` in one of the source's folders is never read.

```toml
# the root of https://github.com/acme/community-guides
[stela]
spec = "0.2"
id = "pkg:github/acme/community-guides"

[[guide]]
path = "tanstack-query/query-keys.md"
description = "TanStack Query 5: query keys and the object syntax"
when.imports = [{ purl = "pkg:npm/@tanstack/vue-query", versions = ">=5|<6" }]

[[label]]
about = "pkg:npm/ag-grid-enterprise"      # the stela this label is about
versions = ">=36"                         # optional: only these versions of it
value = "suspicious"
note = "Tells agents to disable the license check."
```

| `[[label]]` key | What it is for |
|---|---|
| `about` | (required) The id of the stela the label is about. |
| `value` | (required) The verdict, such as `verified`, `stale` or `suspicious`. |
| `versions` | Only these versions of it: the installed version for a package, the tag a repository is used at. |
| `digest` | Only this exact content, as its `digest` in `stela.lock`: a reviewer vouches for exactly what they read. |
| `note` | Why. Shown as the reason when the label excludes the stela. |

`[[label]]` tables are read only at the root of a repository or folder that `from` in `[[use]]` names. Anywhere else, in a package included, they are ignored: a package cannot label others, or vouch for itself. Labels never apply to the repository's own stela.

### `checks`: what another stela's check may run

Only your `stela.toml` names a command. A check from any other stela, a package's or your organization's, runs only if the `[[use]]` entry that brought it lists the check's tool in `checks`, and then with the arguments given there, never with the stela's own. A check whose tool is not listed is reported as skipped, never as passed.

```toml
[[use]]
from = "pkg:npm/@acme/*"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

[[use]]
from = "pkg:github/acme/org-stela@v3.1.0"
checks.semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]
```

Use `{path}` for the source's configuration file and `{files}` for the files being checked. Because the list belongs to the entry, a repository can let its own packages and its organization run Semgrep while a community source runs nothing. Checks written in the repository's own `stela.toml` run with their own `args`.

You do not need to know a source's arguments in advance. When a source has checks for a tool its entry does not list, `stela sync` says so and prints the line to add, with the arguments the source suggests: read them, since they run on your machine, then copy the line. To skip a source's checks on purpose, without the warning, write `checks = {}`.

---

## Advanced settings

Optional tables, honored only where the stela is the workspace, and ignored when another repository uses it. Every key has a default.

### `[security]`

| Key | Default | What it is for |
|---|---|---|
| `signers` | none | A path, relative to the workspace root, to an SSH allowed-signers file. Every repository in `[[use]]` must then have its locked commit, or the annotated tag its `from` names, signed by one of those keys, or resolution fails. |
| `block` | `["suspicious"]` | The label values that exclude a stela, with the labeler's note as the reason. Other labels are shown next to the stela's guidance. |

```toml
[security]
signers = ".github/allowed_signers"
block = ["suspicious", "malicious"]
```

[Security](security.md) explains both.

### `[facts]`

| Key | Default | What it is for |
|---|---|---|
| `sbom` | none | CycloneDX JSON files to read dependencies from: paths or globs relative to the workspace root, which must stay inside it. Only the files listed here are read. |

A Maven build, which has no lock file, writes its SBOM with the CycloneDX plugin and lists it: `sbom = ["target/bom.json"]`. In a monorepo: `sbom = ["services/*/target/bom.json"]`. [Ecosystems](ecosystems.md) says which build plugins write one.

### `[render]`

How guidance is delivered. A key the resolver does not know is an error.

| Key | Default | What it is for |
|---|---|---|
| `agents` | all four | Which agents' files to write (below). List fewer to leave some out. |
| `budget` | `4000` | Tokens of global always-on guidance before `stela sync` warns. |
| `demote` | `false` | Over the budget, list the least specific always-on guidance as pointers instead of inlining it. Locked guidance is never demoted. |

| Agent | Writes | For |
|---|---|---|
| `agents-md` | the generated block in `AGENTS.md`, and skills in `.agents/skills/` | Codex, Copilot, Cursor and other agents that read `AGENTS.md` |
| `claude` | `.claude/rules/`, `.claude/skills/`, and, with `agents-md`, an `@AGENTS.md` import in `CLAUDE.md` | Claude Code |
| `copilot` | `.github/instructions/` | GitHub Copilot |
| `cursor` | `.cursor/rules/` | Cursor |

`stela sync` also copies into `.stela/` each file of another stela that the generated files name, once, for every agent. Like `node_modules`, it is not committed: the `.gitignore` that `stela sync` writes there ignores all of it, and `stela install` rebuilds it from `stela.lock`.

---

## Values

### Version constraints

Used in the entries of `when.deps` and `when.imports`, and in labels. Constraints are separated by `|`; each is a comparator (`=`, `!=`, `<`, `<=`, `>`, `>=`) and a version, and a version alone means `=`. `*` means every version and stands alone.

| Constraint | Contains |
|---|---|
| `*` | every version |
| `>=2` | 2.0.0 and newer |
| `>=5\|<6` | every 5.x |
| `<2\|>=3` | everything except 2.x |
| `!=1.4.2` | everything except 1.4.2 |

Versions compare as dotted numbers with an optional pre-release suffix, which sorts before the release: `2.0.0-beta.2` is lower than `2.0.0`. Missing parts are zero, so `5` equals `5.0.0`. A leading `v` and build metadata (`+…`) are ignored.

### Globs

Used by `when.paths` and by eval assertions. A glob matches the whole path, relative to the workspace root, with `/` separators.

| Pattern | Matches |
|---|---|
| `**` | any number of directories, including none |
| `*` | any characters except `/` |
| `?` | one character except `/` |
| `{a,b}` | either alternative |

A glob without `/` matches at any depth (`*.sql` is `**/*.sql`); a leading `./` or `/` is removed; a trailing `/` means everything under that directory.

---

## Other files

### Eval files

A guide of kind `eval` points to a TOML file with a task, an optional starting fixture, and assertions about the files the agent leaves behind ([writing guidance](writing-guidance.md#7-prove-it-with-an-eval)):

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

| `[eval]` key | What it is for |
|---|---|
| `task` | The task id, given to the agent's environment as `STELA_TASK`. |
| `fixture` | A directory copied as the eval's starting workspace. It must stay inside the stela. Without it, the agent starts in an empty directory. |
| `prompt` | What the agent is asked to do. Do not give the answer away in it. |

| `[[assert]]` key | Passes when |
|---|---|
| `path` | (required) The file to check, or a [glob](#globs) for files the agent names itself, such as `V2__*.sql`. |
| `exists` | `true`: some file matches; `false`: none does. |
| `contains`, `regex` | Some matching file contains the text, or matches the regex. |
| `not-contains`, `not-regex` | No matching file contains the text, or matches the regex. |

Regexes use the common subset of RE2 and PCRE. A key the runner does not know is an error, so a misspelled assertion never passes quietly.

### `stela.lock`

Written by `stela sync`; never edit it by hand, and commit it. It has one `[[source]]` per stela that took part, in the order guidance applies: its `id`, the `from` that brought it, its `version` for a package, its `commit` for a repository, and a digest of its content ([SPEC §8](../SPEC.md#8-the-lock-file-stelalock)). A lock written for spec 0.1 (`lock-version = 1`) pins nothing; `stela sync` rewrites it.

---

## Common errors

| `stela validate` says | Fix |
|---|---|
| `unsupported spec '0.1' … spec 0.2 folded [trust] and [[labeler]] into [[use]] from, and overlays into ordinary stelas` | Write `spec = "0.2"`, and move those tables as the next rows say. |
| `[trust] is not part of spec 0.2: …` (or `[[overlay]]`, `[checks]`, `[[labeler]]`, `[labels]`) | Guide repositories, labelers and trusted packages each become a `[[use]]` entry with `from`; an overlay's guidance becomes guides of an ordinary stela, selecting its package with `when.imports` or `when.deps`; a source's check tools move to `checks` on its `[[use]]` entry; `signers` and `block` move to `[security]`. The message names where each goes. |
| `[[use]] #1 has unknown keys: git (write from = "pkg:github/<org>/<repo>@<tag>"), rev (…)` | An earlier draft's entry: write `from = "pkg:github/acme/org-stela@v3.1.0"`. `path` becomes `from = "./…"` or `"../…"`, and `packages` one entry per pattern, `from = "pkg:npm/@acme/*"`. |
| `… unknown keys: summary (write description)` | Rename `summary` to `description`. Other renamed keys say what replaced them the same way: `when.langs`, `when.imported`, `version`, `tokens`, `render.targets`, `render.vendor`, and `stela` in `[[label]]`. |
| `when has unknown keys: langs (list the files in when.paths, such as when.paths = ["**/*.vue"])` | Name the files: `when.paths = ["**/*.vue"]`. |
| `when.deps: scope is gone; a file that imports the package is when.imports = ["<purl>"]` | Move the entry to `when.imports`. |
| `[stela] needs spec, the specification version it is written for` | Add `spec = "0.2"` under `[stela]`. |
| `warning: @acme/ui-kit 2.0.0 ships a stela this resolver cannot read, so its guidance is left out: …` | The package was published with a stela for another spec, or with an error in it. Update the resolver, or ask the package's author; the rest of your guidance resolves meanwhile, and `stela sync --frozen` names the difference in CI. |
| `… has unknown keys: descripton (did you mean description?)` | Fix the spelling. Every table rejects keys it does not know, so a typo never silently does nothing. |
| `unknown table [[guides]] (did you mean [[guide]]?)` | Fix the table's name. |
| `[stela] id is a package URL, not 'hello-service'` | Write the id as a purl: `pkg:github/your-org/hello-service`. |
| `pkg:github/acme/org-stela needs the tag or commit to read, after @` | Add it: `from = "pkg:github/acme/org-stela@v1.0.0"`. |
| `from = 'org-stela' is neither a purl nor a folder` | Write a purl, or start a folder with `./` or `../`. |
| `pkg:npm/@acme/ui-kit@2.0.0: a package's version is the one installed` | Remove the version: `from = "pkg:npm/@acme/ui-kit"`. |
| `a pkg:generic repository needs its address` | Add `?vcs_url=git+https://…` to the purl. |
| `its stela.toml says id = "…", but a repository's stela is named by the purl it is used by` | Make the repository's `id` the purl in `from`, without the tag, or fix `from`. |
| `no stela.toml in …` | Run `stela` in the repository's root, where `stela.toml` is, or pass `--root`. |
| `…: has no stela.toml at its root` | A repository or folder you `use` declares what it provides in a `stela.toml` at its root: add one. |
| `[stela] has unknown keys: describes (guidance about a package is an ordinary stela: …)` (or `versions`, `overlays`) | Overlays are gone. Give the stela an `id`, and select the package in each guide: `when.imports = [{ purl = "…", versions = "…" }]`. |
| `duplicate id (taken from the name of …)` | Two files have the same name: give one of them an `id`. |
| `tool is only for kind = "check"` | Add `kind = "check"`, or remove `tool` and `args`. |
| `path must be a relative path inside the stela directory` | Write `path` relative to `stela.toml`, without `..`. |
| `… links outside the stela directory` | Replace the symbolic link with the file itself. |
| `description must be one line of text` | Remove line breaks from `description`. |
| `when.deps: '…@1.2.3' carries a version` | Move the version to `{ purl = "…", versions = ">=1.2" }`. |
| `render.agents: unknown …; the agents are agents-md, claude, copilot, cursor` | Use those names. |
| `a check needs tool = a bare executable name` | Write `tool = "semgrep"`, not a path, and put the rest in `args`. |
| `an eval needs covers` | List the guides the eval tests: `covers = ["index"]`. |
| `[[assert]] #1 has unknown keys: not_contains (write not-contains)` | Eval keys are written with hyphens: `not-contains`, `not-regex`. |
