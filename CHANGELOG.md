# Changelog

## Unreleased

- **One schema URL per spec version** ([D37](docs/decisions.md)). The JSON schemas are now in `schema/<spec>/`, at URLs that never change, so an editor checks each `stela.toml` against the spec it declares, not the latest one. A 0.2 manifest's first line is `#:schema https://raw.githubusercontent.com/tinas/stela/main/schema/0.2/stela.schema.json`; 0.2.0-alpha.1 documented `…/schema/stela.schema.json`, which is spec 0.1's again, so 0.1 manifests that point there are right as they are.
- **Missing guidance is never silent** ([D38](docs/decisions.md)). In a clone without `.stela/`, `AGENTS.md` and the rule files now tell the agent that a missing file under `.stela/` means the guidance is not installed, and to tell the user. `stela install --hook`, for session-start hooks, always exits with status 0 and tells the agent which files are still missing and why; `stela install` names them too. Run `stela sync` to update the generated files, and change the session hook in `.claude/settings.json` as [getting started](docs/getting-started.md#5-let-stela-run-on-its-own) shows.
- **`[[inscription]]` is now `[[guide]]`** ([D39](docs/decisions.md)). One unit of guidance, instructions, a skill, a check or an eval, is a guide; its keys are unchanged. Rename the tables in each `stela.toml` (a manifest that still says `[[inscription]]` is refused with the new name) and run `stela sync`, which rewrites `stela.lock`, where each stela now lists its `guides`.
- **A source's checks say how to let them run** ([D40](docs/decisions.md)). When a source has checks for a tool its `[[use]]` entry does not list, `stela sync` and `stela resolve` print the `checks.<tool> = [...]` line to add, with the arguments the source suggests, to read before you copy it; `stela check` says the same. `checks = {}` skips a source's checks on purpose.

## 0.2.0-alpha.1

A pre-release of specification draft 0.2: the manifest format may still change before 0.2.0. It is not on PyPI yet; install it from the tag:

```bash
pipx install "git+https://github.com/tinas/stela@v0.2.0-alpha.1#subdirectory=impl/python"
```

Specification draft 0.2 makes `stela.toml` three tables: `[stela]` (who), `[[inscription]]` (what) and `[[use]]` (whose guidance a repository reads), and makes everything declared, as in CSS: nothing is read unless it is declared, and what is declared later wins ([decisions](docs/decisions.md) D28 to D36). This breaks 0.1 manifests and `stela.lock` files; the resolver says how to update them.

- **One source list, one key.** `[[overlay]]`, `[trust] packages` and `[[labeler]]` become `[[use]]` entries, and each entry names its source with `from`: a repository's purl at a tag (`pkg:github/acme/org-stela@v3.1.0`), installed packages (`pkg:npm/@acme/*`), or a folder (`../org-stela`). A repository or folder has a `stela.toml` at its root that declares what it provides: its guidance and its labels in `[[label]]` tables.
- **No overlays.** A guide for a package that ships none is an ordinary stela: each inscription names its package and versions in `when.imports` or `when.deps`. `[stela] describes`, `versions` and `overlays` are gone, and nothing is replaced behind your back when a package starts shipping its own stela.
- **Declared order is precedence.** Later `[[use]]` entries win, and the workspace's own inscriptions come last. Packages only add guidance: they cannot override or lock. `stela.toml` files in subdirectories are no longer found on their own; a monorepo names a package's folder in `[[use]]`, and globs are always written from the workspace root.
- **Only the workspace's `stela.toml` runs commands.** Every other stela's check, the organization's included, runs only with the tool and arguments its `[[use]]` entry gives in `checks.<tool> = [...]`.
- **Each guidance text exists once.** The files agents read only name it: the `AGENTS.md` block lists every inscription with its condition and location, always-on ones as `@path` imports, and rule files say which file to read. The text is the repository's own file, or the one copy of another stela's file in `.stela/`, which holds nothing else, is not committed, and is rebuilt by `stela install` or `stela sync`, like `node_modules`.
- **One name for one meaning.** `summary` is now `description`; `when.langs` gives way to `when.paths`; `when.imported` and `scope = "import"` to `when.imports`; `[render] targets` to `render.agents`; a label's `stela` to `about`; eval assertions are `not-contains` and `not-regex`. `[stela] version` and `tokens` are gone: a repository's version is its tag. SBOMs are read only where `facts.sbom` lists them. The kind of source `dependency` is now `package`.
- **`stela.lock` lock-version 2**: one `[[source]]` per stela, in the order guidance applies, with the `from` that brought it.
- **`[security]`** holds `signers` (was `[trust] signers`) and `block` (was `[labels] block`).
- **Defaults that match what agents do.** An inscription needs only `path`: `id` defaults to the file name, `kind` to `skill` for a directory and `instructions` for a file, and `load` to `always`. `render.agents` defaults to every agent. `tool` and `args` are allowed only on checks, `covers` only on evals.
- **Ready for PyPI**: a workflow publishes `stelaproto` with PyPI's trusted publishing, no stored token, on a final version tag. Pre-release tags are not published.
- **Examples at the scale of a real company**: shared org, backend and frontend stelas; two services and two dashboards with the same `stela.toml`; one internal package in two versions, each with its own guide.
- [`stela.toml` reference](docs/stela-toml.md): every table and key, what it is for, its default, and the common errors. The JSON schema describes every key, shaped so that Even Better TOML shows each description on hover, and the example manifests start with a `#:schema` line.
- **Mistakes are caught, with the fix.** Every table rejects keys it does not know and suggests the one meant (`descripton (did you mean description?)`, `[[inscriptions]]`); keys of spec 0.1 and of earlier drafts say what replaced them (`summary (write description)`). Commands refuse to run where there is no `stela.toml`, instead of writing agent files there. A repository's purl without a tag, a missing `spec` and an `id` that is not a purl each say what to write.
- **A package's release never stops resolution.** A package's stela this resolver cannot read, such as one for another spec, is left out with a warning, and the rest resolves.
- **`stela validate` guesses nothing.** It checks a manifest for every role it can have, as a repository's own stela and as a source others use, and has no `--source` option.
- **`stela sync` reports what changed**, and only that: it writes nothing when everything is up to date, names the generated files it removes, and says how `stela.lock` moved.
- Path-scoped rules for Copilot and Cursor expand `{a,b}` globs, which their comma-separated patterns would otherwise split. Inscriptions of equal precedence are ordered by stela id, as the specification says.

Updating a 0.1 manifest. Spec 0.1:

```toml
[[use]]
git = "https://github.com/acme/org-stela"
rev = "v3.1.0"

[[overlay]]
path = "../overlays"

[trust]
packages = ["pkg:npm/@acme/*"]
signers = "allowed_signers"

[checks.allow]
semgrep = ["scan", "{files}"]
```

The same in spec 0.2, what others wrote first:

```toml
[[use]]
from = "pkg:npm/@acme/*"
checks.semgrep = ["scan", "{files}"]   # what this entry's packages may run

[[use]]
from = "../guides"                     # an ordinary stela: each inscription names its package in when.imports

[[use]]
from = "pkg:github/acme/org-stela@v3.1.0"
checks.semgrep = ["scan", "{files}"]   # the organization's checks need it too

[security]
signers = "allowed_signers"
```

Each overlay's inscriptions move into the guides stela, with `when.imports = [{ purl = "<its describes>", versions = "<its versions>" }]`. In every `[[inscription]]`, rename `summary` to `description`, write `when.langs = ["vue"]` as `when.paths = ["**/*.vue"]` and `when.imported = true` as `when.imports = ["<the package's purl>"]`, then run `stela sync` and commit `stela.lock` and the agent files.

## 0.1.0

The first release: specification draft 0.1, its reference resolver `stelaproto` (Python, no dependencies), a GitHub Action, and a worked example in four languages.

- The protocol: how an owner writes a stela (Part I of [SPEC.md](SPEC.md)), and how a resolver finds, selects, locks and delivers it (Part II). Guidance comes from the repository itself, from organization and team stelas used over git, from packages, and from community overlays.
- Secure by default ([docs/security.md](docs/security.md)): a stela never runs code; packages are read only when the workspace trusts them; a package's checks run only with tools and arguments the workspace gives, and never a program from inside the workspace; text with hidden Unicode characters is not delivered from packages and overlays; guidance cannot write outside its generated block; other stelas' evals never run unasked; git sources can be required to be signed; labelers can block a stela; and every change shows up in `stela.lock`.
- Dependency facts from installed packages and lock files for npm, Maven and Gradle, PyPI, Go, Cargo, Dart and Conan, and from any CycloneDX SBOM.
- Delivery into `AGENTS.md`, `CLAUDE.md`, the rule files of Claude Code, Copilot and Cursor, and the skill folders agents discover.
- Commands: `resolve`, `facts`, `sync`, `install`, `update`, `lock`, `check`, `eval`, `diff`, `validate` ([docs/cli.md](docs/cli.md)).
- Documentation in [docs/](docs/README.md): a quickstart, guides for organizations and library authors, the philosophy, the security model and the decision log.

```bash
pipx install "git+https://github.com/tinas/stela@v0.1.0#subdirectory=impl/python"
```
