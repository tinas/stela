# `stela.toml` reference

Every stela has one `stela.toml`: a library in its package, an organization or team in its own repository, and every repository that uses Stela at its root. This page describes each table and key: what it is for, how to write it, and what happens when you leave it out. [SPEC.md](../SPEC.md) is the normative text (§3 to §5, and §10 for security). If this page and the specification disagree, the specification wins, and an issue is welcome.

Editors with TOML support (Even Better TOML, Taplo, Tombi) complete and check `stela.toml`, and show these descriptions on hover, when its first line points to the schema:

```toml
#:schema https://raw.githubusercontent.com/tinas/stela/main/schema/stela.schema.json
```

Without that line, an editor cannot tell which schema a `stela.toml` follows, and shows nothing. In VS Code, Even Better TOML (version 0.21) shows the description of a key inside `[[inscription]]`, `[[use]]` and the other `[[…]]` tables when you hover its value, not its name; elsewhere, hovering the name works.

`stela validate <dir>` loads a manifest the way a resolver will, and reports the first problem.

## The tables at a glance

| Table | Where | What it is for |
|---|---|---|
| [`[stela]`](#stela) | every stela | Who the stela is: its id and the spec version |
| [`[[inscription]]`](#inscription) | every stela | One unit of guidance each, and when it applies |
| [`[[use]]`](#use) | workspace | Organization and team stelas this repository reads |
| [`[[overlay]]`](#overlay) | workspace | Community guidance for packages that ship none |
| [`[trust]`](#trust) | workspace | Which packages' guidance is read; who must sign git sources |
| [`[checks.allow]`](#checksallow) | workspace | Which tools a package's checks may run, with which arguments |
| [`[[labeler]]`, `[labels]`](#labeler-labels) | workspace | Whose verdicts about stelas to follow, and which labels exclude a stela |
| [`[facts]`](#facts) | workspace | SBOM files to read dependencies from |
| [`[render]`](#render) | workspace | How the reference resolver writes agent files |

"Workspace" tables are read only from the `stela.toml` at the root of the repository an agent works in. In any other stela they are ignored, with a warning. That keeps every source a repository reads, and everything it trusts, in one file ([philosophy](philosophy.md#6-the-workspace-decides)).

A repository's `stela.toml` that uses most of them, adapted from the [worked example](../examples/ui-app/stela.toml):

```toml
[stela]
spec = "0.1"
id = "pkg:github/acme/ui-app"

[[use]]                                  # the organization's stela, pinned
git = "https://github.com/acme/org-stela"
rev = "v3.1.0"

[trust]
packages = ["pkg:npm/@acme/*"]           # the packages whose guidance this app reads

[checks.allow]                           # how checks from those packages may run
semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]

[render]
targets = ["agents-md", "claude", "copilot", "cursor"]

[[inscription]]                          # the app's own guidance
id = "module-architecture"
kind = "instructions"
path = "docs/agents/module-architecture.md"
summary = "Feature module layout under src/modules"
load = "always"
when.paths = ["src/modules/**"]
```

---

## `[stela]`

Who the stela is. Required in every `stela.toml`.

| Key | Type | Required | What it is for |
|---|---|---|---|
| `spec` | string | yes | The specification version the manifest is written for. Write `"0.1"`. |
| `id` | purl | yes, except in overlays | The stela's name. Every inscription is addressed as `<id>#<inscription id>`. |
| `version` | string | no | The stela's own version, for stelas reached with `[[use]]`. |
| `description` | string | no | One line for people reading the manifest. It is not delivered to agents. |
| `describes` | purl | overlays | The package an overlay speaks for. |
| `versions` | [constraint](#version-constraints) | no | Overlays: the versions of `describes` it applies to. Default `*`. |

**`spec`.** A resolver rejects a manifest for a version it does not support, with a message that names the versions it does, instead of guessing.

**`id`.** A [package URL](https://github.com/package-url/purl-spec) without a version. The `id` appears in every ref (`pkg:npm/@acme/ui-kit#index`), and refs are how overrides, labels, `stela eval --only` and `stela.lock` name guidance, so treat it as stable:

| The stela belongs to | Its `id` |
|---|---|
| a library | the package's own purl: `pkg:npm/@acme/ui-kit`, `pkg:maven/com.acme/billing-client`, `pkg:pypi/acme-billing`, `pkg:cargo/acme-billing`, `pkg:golang/github.com/acme/billing`, `pkg:pub/acme_billing`. It must match: a resolver ignores a package's stela whose `id` is not the package's purl. |
| a repository | the repository: `pkg:github/acme/ui-app` (or `pkg:gitlab/…`, `pkg:bitbucket/…`) |
| an organization or team stela | the repository it lives in: `pkg:github/acme/org-stela` |
| an overlay | leave it out: it defaults to `describes` |

Two stelas with the same `id` in one workspace are an error.

**`version`.** For an organization or team stela, keep it equal to the git tag you release (`version = "3.1.0"` for tag `v3.1.0`). It is shown next to every part the stela delivers (`use 3.1.0`), recorded in `stela.lock`, and matched by a label's `versions`. A library leaves it out: the version of the installed package is used.

**`describes` and `versions`.** Only in overlays. Write one overlay per major version of the package, and say so: `describes = "pkg:npm/@tanstack/vue-query"`, `versions = ">=5|<6"`.

---

## `[[inscription]]`

Each `[[inscription]]` is one unit of guidance: a Markdown file, a skill, a check or an eval, and the conditions under which it applies. Keep each to one subject, so that it can apply exactly where that subject does ([writing guidance](writing-guidance.md#2-one-inscription-one-idea)).

| Key | Type | Default | What it is for |
|---|---|---|---|
| [`id`](#id) | string | required | Its name in this stela |
| [`kind`](#kind) | string | required | `instructions`, `skill`, `check` or `eval` |
| [`path`](#path) | string | required | The content, relative to the stela |
| [`summary`](#summary) | string | the `id` | One line an agent decides from |
| [`load`](#load) | `"always"`, `"on-demand"` | `"on-demand"` | Inline the text, or point to it |
| [`when`](#when-when-an-inscription-applies) | table | always applies | The conditions under which it applies |
| [`tokens`](#tokens) | integer | estimated | Its size, for the context budget |
| [`overrides`](#overrides) | array of refs | none | Other inscriptions it replaces |
| [`locked`](#locked) | boolean | `false` | Whether anything may override it |
| [`tool`, `args`](#tool-and-args-checks) | string, array | checks only | The linter a check runs, and how |
| [`covers`](#covers-evals) | array of ids | evals only | The inscriptions an eval tests |

### `id`

Lower-case letters, digits and hyphens, starting with a letter or a digit (`^[a-z0-9][a-z0-9-]*$`), unique within the stela. It becomes part of the ref and of the names of generated files, so choose it like an API name: renaming it breaks every override, label and eval that names the old ref. An overlay uses the ids the package itself would use, so that its refs stay the same when the package ships its own stela.

### `kind`

| Kind | `path` points to | How it reaches agents |
|---|---|---|
| `instructions` | A Markdown file | Its text inline, or a pointer to it, depending on [`load`](#load) |
| `skill` | A directory with a `SKILL.md`, in the [Agent Skills](https://agentskills.io) format | Copied to the folders where agents discover skills, and listed |
| `check` | A configuration file for [`tool`](#tool-and-args-checks) | Not read by agents: run after edits and in CI, and its findings go back to the agent |
| `eval` | An [eval file](#eval-files) | Never delivered: run by `stela eval`, to test the inscriptions it [`covers`](#covers-evals) |

A kind that contains a dot is an extension kind, such as `com.example.graph-memory`: a resolver that does not know it skips those inscriptions, with a warning. Any other kind is an error.

### `path`

Relative to the directory that holds `stela.toml`: in a jar, `META-INF/stela/`; in a Python wheel, the import package. The path must exist, and must stay inside the stela, also through symbolic links; a manifest that breaks either rule is rejected. Content that already exists stays where it is: point to it instead of moving it.

```toml
path = "agents/index.md"          # instructions: a file
path = "skills/integration-test"  # skill: a directory with SKILL.md
```

### `summary`

One line that says what the guidance is about, written so that an agent can decide from it alone whether to read the rest. It is shown wherever the inscription is listed instead of inlined, and becomes the description of Cursor rules. Without it, the `id` is shown. A line break is an error, because the summary is written into generated files.

```toml
summary = "Flyway migrations are append-only"   # good: says the rule
summary = "Database notes"                      # weak: the agent has to open it to know
```

### `load`

For `instructions` only.

- **`"always"`** puts the text itself in the agent's context: in every session, or, when `when` has `paths` or `langs`, only for matching files. Use it for what must be in mind for every edit in its scope.
- **`"on-demand"`**, the default, puts a pointer instead: the summary, the condition, and where to read the rest. Use it for reference material that matters for some tasks.

Always-on text without `when.paths` or `when.langs` is the most expensive kind of guidance: every agent session pays for it, in every file. Keep it short; [`[render] budget`](#render) warns when it grows. [Where guidance goes](#where-guidance-goes) shows how `load` and `when` combine.

### `when`: when an inscription applies

A table of conditions. All keys that are present must match (AND); within one key, any value may match (OR). A missing or empty `when` always matches. Write it inline, as `when.paths = […]`, or as a `[inscription.when]` table.

| Key | Matches when | Example |
|---|---|---|
| `paths` | the file's path matches one of these [globs](#globs) | `["**/db/migration/**"]` |
| `langs` | the file's language is one of these | `["java", "kotlin"]` |
| `tasks` | the agent's task is one of these | `["review"]` |
| `deps` | the workspace has one of these dependencies, or the file imports it | `["pkg:maven/org.flywaydb/flyway-core"]` |
| `imported` | the file imports the package this stela belongs to (libraries and overlays only) | `true` |

**`paths`.** Globs, relative to the workspace root, or to the directory of a nested `stela.toml`. They become the patterns of the path-scoped rule files that Claude Code, Copilot and Cursor load. A glob without `/` matches at any depth: `*.sql` is `**/*.sql`.

**`langs`.** Language ids from file extensions: `c`, `cpp`, `csharp`, `css`, `dart`, `go`, `html`, `java`, `js`, `kotlin`, `markdown`, `php`, `python`, `ruby`, `rust`, `scala`, `sql`, `svelte`, `swift`, `ts`, `vue`, `yaml` ([SPEC Appendix A](../SPEC.md#appendix-a-language-registry) lists the extensions). A `.vue` or `.svelte` file is also `ts`. An unknown id, such as `typescript`, is an error.

**`tasks`.** `feature`, `fix`, `refactor`, `test`, `review`, `upgrade`, `docs`, or an extension task that contains a dot. A file cannot know the agent's task, so task-specific guidance reaches agents as a pointer, "When the task is review: …", and `stela resolve <file> --task review` shows it.

**`deps`.** Each entry is a purl without a version, which matches when the workspace has that dependency at any version, or a table with more conditions:

```toml
when.deps = ["pkg:maven/org.flywaydb/flyway-core"]                        # the build uses Flyway
when.deps = [{ purl = "pkg:npm/@acme/ui-kit", versions = ">=2" }]         # ui-kit 2.0 or newer is installed
when.deps = [{ purl = "pkg:npm/@tanstack/vue-query", scope = "import" }]  # this file imports it
```

`scope` is `"workspace"` (the default: the dependency is installed) or `"import"` (the file imports it). A version in the purl itself, such as `pkg:npm/vue@3.5.0`, is an error: put it in `versions`. Stela reads dependencies from installed packages, lock files and SBOMs, never from build files ([ecosystems](ecosystems.md)).

**`imported`.** In a library's own stela or an overlay, `when.imported = true` limits guidance to files that import the library. It is usually right for a library guide: it matters where the library is used, not everywhere it is installed. Elsewhere it is ignored, with a warning.

### `tokens`

The content's size in tokens, if you know it. [`[render] budget`](#render) adds up always-on guidance with it; without it, the resolver estimates four characters per token.

### `overrides`

The refs of inscriptions that this one replaces. While this inscription applies, each of them is excluded, with the reason "overridden by" and this inscription's ref.

```toml
overrides = ["pkg:maven/org.springframework.boot/spring-boot#patterns"]
```

You can only override more general guidance. From lowest to highest precedence: overlays, dependency stelas, used stelas (a later `[[use]]` entry higher), the workspace stela, nested workspace stelas (a deeper one higher). Overriding an inscription of equal or higher precedence, or a [locked](#locked) one, is an error. Without `overrides`, conflicting guidance is all delivered, from general to specific, and agents are told that the later part wins.

### `locked`

`locked = true` means no other inscription may override this one. It is honored in the workspace stela and in used stelas, which is where organization policy lives, and ignored, with a warning, in packages and overlays. Use it for rules no repository may replace, such as the organization's check for committed credentials.

### `tool` and `args` (checks)

`tool` is the executable a check runs: a bare name without a path, looked up in the absolute directories on `PATH`. `args` are its arguments, where `{path}` stands for the absolute path of the check's configuration file and `{files}` for the files being checked, one argument each. The tool should write [SARIF](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) to standard output; a result at level `error` fails the check.

```toml
[[inscription]]
id = "transactional-private"
kind = "check"
path = "checks/transactional-private.yml"
summary = "@Transactional on a private method has no effect"
tool = "semgrep"
args = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]
when.langs = ["java"]
```

In a package's or an overlay's stela, `args` are ignored: the check runs only if the workspace lists its tool in [`[checks.allow]`](#checksallow), with the arguments given there, and never with a program found inside the workspace. A package supplies configuration, not a command line.

### `covers` (evals)

The ids of inscriptions in the same stela that an eval tests. Required for evals. The eval runner writes those inscriptions into the eval's workspace before it runs the agent, and a failing eval names them, so their owner knows what went stale.

### Where guidance goes

How `load` and `when` decide where the reference resolver writes an inscription:

| The inscription | Becomes | Written to |
|---|---|---|
| `load = "always"`, no `when` | global | Inlined in `AGENTS.md`, which every agent reads |
| `load = "always"`, `when` with only `paths` and/or `langs` | scoped | A rule file per agent that loads only for matching files, with the text inlined; listed in `AGENTS.md` |
| `load = "on-demand"`, no `when` | global | A pointer in `AGENTS.md`, under "Read when relevant" |
| `load = "on-demand"`, only `paths` and/or `langs` | scoped | Rule files that point to it; listed in `AGENTS.md` |
| `when` with `tasks`, `imported`, or a `deps` entry with `scope = "import"` | conditional | A pointer that states the condition: "When the task is review: …" |
| `when.deps` that the workspace does not meet | excluded | Nowhere; `stela resolve` says why |
| `kind = "skill"` | | Copied to the skill folders of your [targets](#render), and listed |
| `kind = "check"` | | Listed under "Checks" in `AGENTS.md`; run by `stela check` |
| `kind = "eval"` | | Nowhere; run by `stela eval` |

Run `stela resolve <file>` to see what applies to one file and why, and `stela sync` to write it.

---

## Workspace tables

### `[[use]]`

An organization or team stela that this repository reads. Each entry has either `git` and `rev`, or `path`:

```toml
[[use]]                                        # first: the most general
git = "https://github.com/acme/org-stela"
rev = "v3.1.0"

[[use]]                                        # later entries take precedence
git = "https://github.com/acme/backend-stela"
rev = "v2.3.0"
```

| Key | What it is for |
|---|---|
| `git` | The repository's URL, over `https`, `ssh` or `file`. |
| `rev` | A tag or a commit. A branch works, but `stela update` is then what moves it, so a tag says better what you reviewed. |
| `path` | Instead of `git`: a directory relative to the workspace root, for monorepos and examples. |

Whatever `rev` names, `stela.lock` pins the commit it resolved to; a moved tag changes nothing until `stela update`. List the organization first and teams after it, because later entries take precedence. A used stela's own `[[use]]` is ignored: every source a repository reads is listed in its own `stela.toml`.

### `[[overlay]]`

A collection of overlays: community stelas for packages that ship none yet. It takes the same keys as `[[use]]`. Every `stela.toml` with `describes` in the collection is an overlay, laid out as `<purl-type>/<namespace>/<name>/<major>/stela.toml`. An overlay applies only while its package is installed in a version it covers, and never when the package ships a trusted stela of its own. Overlays need no `[trust]` entry: listing the collection is the trust.

### `[trust]`

| Key | Default | What it is for |
|---|---|---|
| `packages` | none | The installed packages whose stelas are read: purls, or prefixes ending in `*`. |
| `signers` | none | A path, relative to the workspace root, to an SSH allowed-signers file. |

```toml
[trust]
packages = ["pkg:npm/@acme/*", "pkg:maven/com.acme/*"]
signers = ".github/allowed_signers"
```

By default no package's guidance is read, and `stela sync` names the packages that ship guidance you left out. Trust your own scopes and add others one by one: a pattern like `pkg:npm/*` trusts every package you install. With `signers`, every git source in `[[use]]`, `[[overlay]]` and `[[labeler]]` must have its locked commit, or the annotated tag `rev` names, signed by one of those keys, or resolution fails. [Security](security.md) explains both.

### `[checks.allow]`

The tools that checks from packages and overlays may run, each with the arguments it runs with. It is the only way such a check runs; checks from the workspace's own and used stelas run with their own `args`.

```toml
[checks.allow]
semgrep = ["scan", "--metrics=off", "--config", "{path}", "--sarif", "--quiet", "{files}"]
```

Keys are bare executable names. Use `{path}` for the package's configuration file and `{files}` for the files being checked. A check whose tool is not listed is reported as skipped, never as passed.

### `[[labeler]]`, `[labels]`

A labeler publishes verdicts about stelas, such as "verified", "stale" or "suspicious", in a [`labels.toml`](#labelstoml). Each `[[labeler]]` takes the keys of `[[use]]` and names the directory or repository that holds it.

```toml
[[labeler]]
git = "https://github.com/acme/stela-labels"
rev = "v1.4.0"

[labels]
block = ["suspicious", "malicious"]    # default: ["suspicious"]
```

A stela that carries a label listed in `block` is excluded, with the labeler's note as the reason. Other labels are shown next to the stela's guidance. Labels never apply to the workspace's own stela.

### `[facts]`

| Key | Default | What it is for |
|---|---|---|
| `sbom` | `bom.json`, `sbom.json`, `*.cdx.json`, `target/bom.json`, `build/reports/bom.json`, `build/reports/cyclonedx/bom.json` | CycloneDX JSON files to read dependencies from: paths or globs relative to the workspace root, which must stay inside it. Setting it replaces the defaults. |

Use it when your build writes its SBOM elsewhere, such as in a monorepo: `sbom = ["services/*/target/bom.json"]`. [Ecosystems](ecosystems.md) says which build plugins write one.

### `[render]`

Settings of the resolver that writes the agent files. The keys below are the reference resolver's; another resolver ignores keys it does not know.

| Key | Default | What it is for |
|---|---|---|
| `targets` | `["agents-md"]` | Which agents' files to write (below). |
| `vendor` | `false` | `true` commits `.stela/` like Go's `vendor/`, so that no install step is needed. |
| `budget` | `4000` | Tokens of global always-on guidance before `stela sync` warns. |
| `demote` | `false` | Over the budget, list the least specific always-on guidance as pointers instead of inlining it. Locked guidance is never demoted. |

| Target | Writes | For |
|---|---|---|
| `agents-md` | the generated block in `AGENTS.md`, and skills in `.agents/skills/` | Codex, Copilot, Cursor and other agents that read `AGENTS.md` |
| `claude` | `.claude/rules/`, `.claude/skills/`, and, with `agents-md`, an `@AGENTS.md` import in `CLAUDE.md` | Claude Code |
| `copilot` | `.github/instructions/` | GitHub Copilot |
| `cursor` | `.cursor/rules/` | Cursor |

---

## Values

### Version constraints

Used by `versions` in overlays, in `when.deps` and in labels. Constraints are separated by `|`; each is a comparator (`=`, `!=`, `<`, `<=`, `>`, `>=`) and a version, and a version alone means `=`. `*` means every version and stands alone.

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

An inscription of kind `eval` points to a TOML file with a task, an optional starting fixture, and assertions about the files the agent leaves behind ([writing guidance](writing-guidance.md#7-prove-it-with-an-eval)):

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
| `not_contains`, `not_regex` | No matching file contains the text, or matches the regex. |

Regexes use the common subset of RE2 and PCRE.

### `labels.toml`

What a [labeler](#labeler-labels) publishes:

```toml
[labeler]
name = "acme-security"

[[label]]
stela = "pkg:npm/ag-grid-enterprise"   # a stela id
versions = ">=36"                     # optional: the installed version, or a used stela's version
digest = "sha256:…"                   # optional: only this exact content, as in stela.lock
value = "suspicious"
note = "Tells agents to disable the license check."
```

### `stela.lock`

Written by `stela sync`; never edit it by hand, and commit it. It records every stela that took part, with its version, its commit for git sources, and a digest of its content ([SPEC §8](../SPEC.md#8-the-lock-file-stelalock)).

---

## Common errors

| `stela validate` says | Fix |
|---|---|
| `id must match ^[a-z0-9][a-z0-9-]*$` | Use lower-case letters, digits and hyphens in inscription ids. |
| `path must be a relative path inside the stela directory` | Write `path` relative to `stela.toml`, without `..`. |
| `… links outside the stela directory` | Replace the symbolic link with the file itself. |
| `summary must be one line of text` | Remove line breaks from `summary` and `description`. |
| `when.langs: unknown language 'typescript'` | Use the ids under [`when`](#when-when-an-inscription-applies): `ts`, `js`, `python`, … |
| `when.deps: '…@1.2.3' carries a version` | Move the version to `{ purl = "…", versions = ">=1.2" }`. |
| `a check needs tool = a bare executable name` | Write `tool = "semgrep"`, not a path, and put the rest in `args`. |
| `an eval needs covers` | List the inscriptions the eval tests: `covers = ["index"]`. |
| `unsupported spec '0.2'` | Write `spec = "0.1"`, or update the resolver. |
