# Stela in each ecosystem

Selection, precedence, the lock file and rendering work the same in every language. Only one part is specific to an ecosystem: reading the **facts** (which dependencies are installed, and which of them a file imports) and finding a stela that a library ships in its package. This page covers that part for each ecosystem.

To see what Stela reads in a repository, run `stela facts`. It prints every dependency with its version and the file it came from, and warns when a build file yielded nothing:

```console
$ stela facts --root examples/dashboards/campaign-dashboard
{
  "root": "…/examples/dashboards/campaign-dashboard",
  "path": null,
  "task": null,
  "imports": [],
  "deps": {
    "pkg:npm/@acme/ui-kit": {
      "version": "2.0.0",
      "origin": "node_modules/@acme/ui-kit/package.json"
    },
    "pkg:npm/@tanstack/vue-query": {
    …
```

| Ecosystem | Dependencies, most exact first | `imports` of a file | A library's stela |
|---|---|---|---|
| [npm, pnpm, yarn](#npm-pnpm-and-yarn) | `node_modules/`, `package-lock.json` | `import`, `require` | package root |
| [Maven, Gradle](#maven-and-gradle) | `gradle.lockfile`, or a CycloneDX SBOM that `facts.sbom` lists | `import a.b.c;` | `META-INF/stela/` in the jar |
| [Cargo](#cargo) | `Cargo.lock` | `use name::` | crate root |
| [Go](#go) | `go.mod` | import paths | module root |
| [Dart, Flutter](#dart-and-flutter) | `pubspec.lock` | `import 'package:name/…'` | package root |
| [Conan](#conan) | `conan.lock` | `#include <name/…>` | not yet |
| [PyPI](#pypi) | `.venv/`, `uv.lock`, `poetry.lock`, pinned `requirements.txt` | `import x`, `from x import` | an import package |
| [No package manager](#code-without-a-package-manager) | an SBOM that `facts.sbom` lists, if any | none | a `[[use]]` stela |

A package's stela is read only if the workspace names the package with `from` in `[[use]]`: `from = "pkg:npm/@acme/*"` ([SPEC.md §10.2](../SPEC.md#102-packages-are-trusted-explicitly)). Everywhere, run `stela sync` after dependencies change, and commit what it writes ([getting-started.md](getting-started.md#5-let-stela-run-on-its-own)).

Every ecosystem can also provide its dependencies as a [CycloneDX](https://cyclonedx.org) JSON SBOM. Stela reads only the SBOMs that the workspace's `stela.toml` lists, as paths or globs:

```toml
[facts]
sbom = ["services/*/target/bom.json"]
```

## npm, pnpm and yarn

**Dependencies.** The packages installed in `node_modules/` (pnpm's symlinked layout included), else `package-lock.json`. `pnpm-lock.yaml`, `yarn.lock` and Yarn Plug'n'Play are not read yet: install with a `node_modules/` linker, or generate an SBOM with [`@cyclonedx/cyclonedx-npm`](https://github.com/CycloneDX/cyclonedx-node-npm) and list it in `facts.sbom`.

**Imports.** `import … from 'x'`, `import('x')` and `require('x')`. The package is the first path segment, or the first two for `@scope/name`. Relative paths and `node:` built-ins are ignored.

**Shipping a stela in a library.** Put `stela.toml` at the package root, its content next to it (for example in `agents/`), and list both in `package.json`: `"files": ["dist", "stela.toml", "agents"]`. Its `id` is `pkg:npm/<name>`.

**When to sync.** After every install, from a `postinstall` script ([getting-started.md](getting-started.md#5-let-stela-run-on-its-own)).

## Maven and Gradle

**Dependencies.** From `gradle.lockfile`, if the build uses [Gradle's dependency locking](https://docs.gradle.org/current/userguide/dependency_locking.html), or else from a CycloneDX SBOM that the build writes. Stela does not read `pom.xml` or `build.gradle`: they are programs, not records of what was resolved. The SBOM is the standard record, with exact versions and transitive dependencies:

- Maven: the [CycloneDX Maven plugin](https://github.com/CycloneDX/cyclonedx-maven-plugin), goal `makeAggregateBom`, writes `target/bom.json`.
- Gradle: the [CycloneDX Gradle plugin](https://github.com/CycloneDX/cyclonedx-gradle-plugin), `id("org.cyclonedx.bom")` and task `cyclonedxBom`, writes `build/reports/bom.json`, or `build/reports/cyclonedx/bom.json` from version 3.

List the file in `stela.toml`, so that Stela reads it:

```toml
[facts]
sbom = ["target/bom.json"]
```

Generate it before `stela sync` everywhere, CI included, so that every machine resolves the same facts.

**Imports.** `import a.b.c;` and `import static …` match the dependency whose group id is the longest prefix of the import. This works when a library's packages start with its group id (`org.springframework…`), which is common but not universal: `com.fasterxml.jackson.core:jackson-databind` lives in `com.fasterxml.jackson.databind`. For such libraries, select on `when.deps` (the dependency is present) or on `when.paths` instead of `when.imports`.

**Shipping a stela in a library.** Put `stela.toml` and its content under `src/main/resources/META-INF/stela/`, so that both land in the jar under `META-INF/stela/`. Paths in that `stela.toml` are relative to `META-INF/stela/`, and its `id` is the library's own purl, such as `pkg:maven/com.acme/billing-client`. Stela finds the jar in `~/.m2/repository` or in Gradle's cache (`~/.gradle/caches/modules-2`), so it needs the exact version, from the lock file or the SBOM. For other repositories, set `STELA_MAVEN_REPO` to a list of directories laid out like `~/.m2/repository`.

**In CI**, build (or generate the SBOM) before `stela sync --frozen`:

```yaml
- run: ./mvnw -B -q package -DskipTests      # fills ~/.m2 and, with the CycloneDX plugin, writes target/bom.json
- run: stela sync --frozen
- run: test -z "$(git status --porcelain)"   # no generated file changed or new
```

## Cargo

**Dependencies.** `Cargo.lock`. Commit it, also for libraries, or Stela has no versions to read.

**Imports.** `use name::…` and `extern crate name`, with `_` and `-` treated alike.

**Shipping a stela in a library.** Put `stela.toml` at the crate root and make sure `cargo package` includes it and its content (check `include` and `exclude` in `Cargo.toml`). Its `id` is `pkg:cargo/<name>`. Stela finds the crate in `vendor/` (after `cargo vendor`) or in the registry cache under `$CARGO_HOME` (default `~/.cargo`).


## Go

**Dependencies.** The `require` directives in `go.mod`.

**Imports.** Import paths, matched to the module whose path is a prefix (`github.com/acme/billing/client` belongs to `github.com/acme/billing`).

**Shipping a stela in a library.** Put `stela.toml` at the module root; the module zip includes it. Its `id` is `pkg:golang/<module path>`. Stela finds the module in `vendor/` (after `go mod vendor`) or in the module cache (`$GOMODCACHE`, default `~/go/pkg/mod`), so run `go mod download` first.


## Dart and Flutter

**Dependencies.** `pubspec.lock`. Stela finds each package where `dart pub get` put it, through `.dart_tool/package_config.json`, so run `dart pub get` (or `flutter pub get`) first.

**Imports.** `import 'package:name/…'` and `export 'package:name/…'`.

**Shipping a stela in a library.** Put `stela.toml` at the package root; `dart pub publish` includes it. Its `id` is `pkg:pub/<name>`. A package that already ships [skills](https://dart.dev/tools/pub/package-skills) in `skills/<package>-<name>/` lists them in that `stela.toml` ([see below](#packages-that-already-ship-skills-or-docs)).


## Conan

**Dependencies.** The `requires` in `conan.lock`.

**Imports.** `#include <name/…>` and `#include "name/…"`, where `name` is a Conan package.

**Shipping a stela in a library.** Not supported by the reference resolver yet: Conan 2 keeps packages in a hashed cache that Stela cannot map to a package without running Conan. Until then, publish C and C++ guidance in a team or community stela that repositories `[[use]]`, with `when.imports` naming the package.

## PyPI

**Dependencies.** The distributions installed in the workspace's virtual environment (`.venv/` or `venv/`, else the one `$VIRTUAL_ENV` names), else `uv.lock`, `poetry.lock`, or `==` pins in `requirements.txt`. Names are normalized as in PEP 503.

**Imports.** `import x` and `from x import …`. With a virtual environment, Stela knows each distribution's import names from its `top_level.txt` or `RECORD`, so `import bs4` belongs to `beautifulsoup4`. From a lock file alone it matches by name.

**Shipping a stela in a library.** Put `stela.toml` and its content inside one of the distribution's top-level import packages, for example `acme_billing/stela.toml` and `acme_billing/agents/`, and make sure the wheel includes them (package data in setuptools, `include` in Hatch). Paths in that `stela.toml` are relative to the package, and its `id` is `pkg:pypi/<name>`. Stela finds it through the wheel's `RECORD` in the virtual environment.

## Code without a package manager

SQL, shell scripts, Terraform, Dockerfiles and configuration files have no dependencies to read, and that is fine. Selection still has the file's path and the task:

```toml
[[inscription]]
id = "migrations"
kind = "instructions"
path = "migrations.md"
load = "always"
when.paths = ["**/db/migration/**"]                 # where the file is
when.deps = ["pkg:maven/org.flywaydb/flyway-core"]  # optional: only where Flyway is in the build
```

Select files of one kind by their extension, such as `when.paths = ["**/*.sql"]` or `["**/*.tf"]`. Guidance for such code usually lives in the repository's own stela or in a team stela.

## Packages that already ship skills or docs

Some packages already ship guidance in their own format, such as Agent Skills in a `skills/` folder (TanStack Intent, Dart's package skills) or bundled documentation (Next.js). Stela does not read those formats for them: the format belongs to its owner. A library that wants Stela adds a `stela.toml` that lists the files it already ships, without moving them:

```toml
[stela]
spec = "0.2"
id = "pkg:npm/@acme/query"

[[inscription]]
path = "skills/fetching"            # the existing skills/fetching/SKILL.md: a skill named "fetching"
when.imports = ["pkg:npm/@acme/query"]
```

Until it does, a guide in your organization's or a community stela can do the same for it.

## Adding an ecosystem

An ecosystem needs three things, all in the resolver's fact extraction: reading the installed dependencies as purls, mapping a file's imports to those purls, and, if libraries should ship stelas, finding an installed package's directory. Selection and everything after it stay the same. [SPEC.md, Appendix A and B](../SPEC.md#appendix-a-ecosystem-bindings) describe the existing bindings; proposals for new ones are welcome as issues.
