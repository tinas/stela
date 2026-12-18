# Decisions

This file records the design decisions behind Stela and why they were made. We build in the open: every decision that shapes the spec is written down here before or together with the change that implements it. Proposals to revisit a decision are welcome as issues.

Format: each entry states the decision, the reasons, and the alternatives that were considered.

---

## D1. The name is Stela

**Decision.** The protocol is called Stela. The manifest is `stela.toml`, the lock file is `stela.lock`, the materialized directory is `.stela/`, the CLI is `stela`, and the package and organization name is `stelaproto`.

**Why.** A stela is a stone slab carved with laws or records and set up in public. Hammurabi's code and the Orkhon inscriptions were published this way. That matches the protocol's three properties: guidance is public, fixed to a version, and placed where it applies. The Latin form *stela* was chosen over the Greek *stele* because it is pronounced unambiguously. The `-proto` suffix follows `atproto`.

**Considered.** Cairn, Lore, Idiom, Prior, Contextfile, Nomos, Kanon, OAK, Writ. Most short words are taken on npm, PyPI and GitHub. Names containing "agent" were rejected because they suggest agent-to-agent communication (A2A), which Stela is not.

## D2. Manifests are TOML

**Decision.** `stela.toml` and `stela.lock` are TOML 1.0.

**Why.** TOML has a stable 1.0 specification and no implicit type coercion (unlike YAML's `no` → `false`). It allows comments, and it is already familiar from Cargo, pyproject, uv and Codex configuration. Python 3.11+ parses it with the standard library, so the reference resolver has zero dependencies. Content files are not affected: they stay Markdown and Agent Skills, including their YAML front matter.

**Considered.** YAML (more common in CI configuration, but ambiguous typing). JSON (no comments, unpleasant to write by hand).

## D3. Everything is addressed with purl

**Decision.** Stelae and dependencies are identified by [package URLs](https://github.com/package-url/purl-spec). Inscriptions are addressed as `<purl>#<id>`.

**Why.** purl is already the cross-ecosystem identifier used by SBOM formats (CycloneDX, SPDX) and vulnerability databases. It has types for npm, Maven, Cargo, Go, PyPI, Conan and GitHub. One identifier scheme covers packages, organization packs and repositories alike.

## D4. Version ranges use vers comparators

**Decision.** Constraints are written in the comparator syntax of the purl project's vers specification (`>=5|<6`), with the scheme implied by the purl type.

**Why.** Every ecosystem has its own range syntax (`^5`, `[5,6)`, `~=5.0`). Defining another one would fragment the format. vers was designed for exactly this cross-ecosystem purpose.

## D5. Guidance is selected from facts, not from package managers

**Decision.** Selection runs on a small fact model: deps, path, langs, imports and task. Ecosystem-specific code is limited to extracting those facts.

**Why.** Some languages have no package manager or import system (SQL), and some have several (C++). Facts make the protocol language-agnostic. The selection logic is the same everywhere, and supporting a new ecosystem means writing one extractor.

## D6. Render into existing agent formats instead of asking vendors to adopt

**Decision.** Resolvers write `AGENTS.md` blocks, Claude rules, Copilot instruction files and Cursor rules.

**Why.** Adoption must not depend on any vendor. EditorConfig spread through plugins long before editors supported it natively. Native support (for example via an MCP `resolve` call) can come later without changing manifests.

## D7. Dependencies can never execute code through Stela

**Decision.** Checks name a tool on `PATH`. Shipped files are only passed as configuration. Checks from dependencies and overlays require an explicit workspace allowlist.

**Why.** Package install scripts showed what happens when installing a dependency can run code. Agent hooks shipped by dependencies would repeat that at a worse moment: while an agent acts with the developer's permissions. Deterministic enforcement is still possible through existing linters that read configuration.

## D8. Overlays follow the DefinitelyTyped model

**Decision.** Packages that do not ship a stela can be described by overlay stelae. These are lower in precedence and ignored once the package ships its own.

**Why.** Standards that wait for every author to adopt them never start. TypeScript solved the same problem with community type packages that later moved into the libraries themselves. Overlay refs use the package's own purl, so they stay stable through that move.

## D9. Precedence is by source, overrides are explicit

**Decision.** Overlay < dependency < use < workspace < nested workspace. An inscription replaces another only by naming it in `overrides`. Organization policy can be `locked`.

**Why.** Conflicts between natural-language instructions cannot be detected reliably by machines. So the protocol does not guess. It orders output from general to specific and lets authors state replacements explicitly. Rules that must hold are written as checks, not prose.

## D10. The lock file records inputs, not results

**Decision.** `stela.lock` lists the stelae (with digests) that took part in resolution, not the per-file active sets.

**Why.** Per-file results depend on the target and would make the lock huge and noisy. Recording the inputs is enough for reproducibility, and it makes dependency-update pull requests show exactly which guidance changed.

## D11. Evals are part of the protocol

**Decision.** `eval` is a core inscription kind with a defined file format and runner contract.

**Why.** Keeping guidance current is usually treated as a discipline problem. Evals turn it into a measurement: an author can see in CI when guidance stops leading agents to correct code.

## D12. Reference resolver in Python, standard library only

**Decision.** The reference implementation is a Python 3.11+ package with no third-party dependencies.

**Why.** It must run anywhere a Java, C++ or SQL team works, without pulling in a JavaScript toolchain. With no dependencies it is also easy to audit. Ports to other languages are welcome. The conformance suite (`conformance/`) defines correct behaviour independently of this implementation.

## D13. Agents read; hooks and CI run

**Decision.** Agents consume Stela only through files they already load. Running `stela` is the job of install scripts, session hooks and CI, which the workspace owner configures. The resolver makes each of these one line: `stela sync --quiet` for a session-start hook, `stela check --hook` for an after-edit hook, and `stela sync --frozen` for CI. `stela sync` also makes `CLAUDE.md` import `AGENTS.md`, because Claude Code reads guidance through `CLAUDE.md`.

**Why.** An instruction to an agent ("run this tool before you edit") is a soft guarantee: agents skip it, and it costs tokens on every task. Whatever must happen is wired to hooks and CI, where it runs every time. Reading generated files needs no cooperation at all. Hooks come only from the workspace owner, never from a dependency (D7).

**Considered.** Asking agents to call `stela resolve` before every edit (unreliable and slow). An MCP server the agent queries live, which is planned for 0.2 as an addition, not as the only way in.

## D14. `.stela/` is like `node_modules`; the lock pins

**Decision.** `.stela/` holds the materialized copies of other stelae and is not committed by default. `stela.lock` is committed and is an input: `stela sync` stays on the locked commit of each git source until `rev` changes or `stela update` runs, and `stela sync --frozen` fails in CI when the lock is stale. The generated agent files are committed; they reference `.stela/` the way code references installed packages. A workspace can set `[render] vendor = true` to commit `.stela/` as well.

**Why.** This is the model every package manager already teaches: `package.json`, `pnpm-lock.yaml` and `node_modules` map to `stela.toml`, `stela.lock` and `.stela/`. With the lock as an input, a moved tag or changed content cannot silently change what agents read; it shows up as a lock change in review. Always-on guidance is inlined in committed files, so it reaches agents from a plain clone. Linked guidance needs a sync, which runs like an install: from a postinstall script, a session-start hook, a cloud agent's setup step, or by hand.

**Considered.** Committing `.stela/` by default, as Go's `vendor/` and Yarn's Zero-Installs do. It removes the install step, but it puts copies of every library's guidance into each repository, and it made the lock look redundant. It stays available as the `vendor` option.

