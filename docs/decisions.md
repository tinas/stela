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

**Decision.** Stelas and dependencies are identified by [package URLs](https://github.com/package-url/purl-spec). Inscriptions are addressed as `<purl>#<id>`.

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

## D7. A stela can never run code

**Decision.** A check names a tool on `PATH`, and the files a stela ships are only ever passed to it as configuration. A check from a package or an overlay runs only with a tool the workspace lists in `[checks.allow]`, and with the arguments the workspace gives there, never its own. A stela can never install a hook.

**Why.** Package install scripts showed what happens when installing a dependency can run code. Hooks shipped by dependencies would repeat that at a worse moment: while an agent acts with the developer's permissions. Allowing a tool is not enough, because the arguments are part of the command: a package that could pass `--output ~/.bashrc` to an allowed linter could write files. A package supplies configuration; the workspace owns the command line. Deterministic enforcement stays possible through linters that read configuration. For the same reason, a package's check never runs a program found inside the workspace: `node_modules/.bin` and virtual environments are where installed packages put programs, and one named `semgrep` would otherwise run in place of the real one, with a package manager that blocks install scripts or not. Tools are looked up only in absolute `PATH` directories, never in the current directory.

## D8. Overlays follow the DefinitelyTyped model

**Decision.** Packages that do not ship a stela can be described by an overlay stela. An overlay is lower in precedence, and ignored once the package ships its own.

**Why.** Standards that wait for every author to adopt them never start. TypeScript solved the same problem with community type packages that later moved into the libraries themselves. Overlay refs use the package's own purl, so they stay stable through that move.

## D9. Precedence is by source, overrides are explicit

**Decision.** Overlay < dependency < use < workspace < nested workspace. An inscription replaces another only by naming it in `overrides`. Organization policy can be `locked`.

**Why.** Conflicts between natural-language instructions cannot be detected reliably by machines. So the protocol does not guess. It orders output from general to specific and lets authors state replacements explicitly. Rules that must hold are written as checks, not prose.

## D10. The lock file records inputs, not results

**Decision.** `stela.lock` lists the stelas (with digests) that took part in resolution, not the per-file active sets.

**Why.** Per-file results depend on the target and would make the lock huge and noisy. Recording the inputs is enough for reproducibility, and it makes dependency-update pull requests show exactly which guidance changed.

## D11. Evals are part of the protocol

**Decision.** `eval` is a core inscription kind with a defined file format and runner contract. A runner runs the workspace's own evals; another stela's only when asked for it by name (D22).

**Why.** Keeping guidance current is usually treated as a discipline problem. Evals turn it into a measurement: an author can see in CI when guidance stops leading agents to correct code. The author's CI is where a stela's evals belong.

## D12. Reference resolver in Python, standard library only

**Decision.** The reference implementation is a Python 3.11+ package with no third-party dependencies.

**Why.** It must run anywhere a Java, C++ or SQL team works, without pulling in a JavaScript toolchain. With no dependencies it is also easy to audit. Ports to other languages are welcome. The conformance suite (`conformance/`) defines correct behaviour independently of this implementation.

## D13. Agents read; hooks and CI run

**Decision.** Agents consume Stela only through files they already load. Running `stela` is the job of install scripts, session hooks and CI, which the workspace owner configures. The resolver makes each of these one line: `stela install --quiet` for a session-start hook (D15), `stela check --hook` for an after-edit hook, and `stela sync --frozen` for CI. `stela sync` also makes `CLAUDE.md` import `AGENTS.md`, because Claude Code reads guidance through `CLAUDE.md`.

**Why.** An instruction to an agent ("run this tool before you edit") is a soft guarantee: agents skip it, and it costs tokens on every task. Whatever must happen is wired to hooks and CI, where it runs every time. Reading generated files needs no cooperation at all. Hooks come only from the workspace owner, never from a dependency (D7).

**Considered.** Asking agents to call `stela resolve` before every edit: unreliable and slow. An MCP server the agent queries live: built and then removed before 0.1, because files already reach every agent, and a second channel is a second thing to secure and keep consistent.

## D14. `.stela/` is like `node_modules`; the lock pins

**Decision.** `.stela/` holds the materialized copies of other stelas and is not committed by default. `stela.lock` is committed and is an input: `stela sync` stays on the locked commit of each git source until `rev` changes or `stela update` runs, and `stela sync --frozen` fails in CI when the lock is stale. The generated agent files are committed; they reference `.stela/` the way code references installed packages. A workspace can set `[render] vendor = true` to commit `.stela/` as well.

**Why.** This is the model every package manager already teaches: `package.json`, `pnpm-lock.yaml` and `node_modules` map to `stela.toml`, `stela.lock` and `.stela/`. With the lock as an input, a moved tag or changed content cannot silently change what agents read; it shows up as a lock change in review. Always-on guidance is inlined in committed files, so it reaches agents from a plain clone. Linked guidance needs a sync or an install, as packages do: a sync from a postinstall script or by hand, an install from a session-start hook or a cloud agent's setup step (D15).

**Considered.** Committing `.stela/` by default, as Go's `vendor/` and Yarn's Zero-Installs do. It removes the install step, but it puts copies of every library's guidance into each repository, and it made the lock look redundant. It stays available as the `vendor` option.

## D15. Hooks install; they never sync

**Decision.** `stela install` rebuilds `.stela/` from `stela.lock` and writes nothing else, like `npm ci` or `pnpm install --frozen-lockfile`. Session-start hooks and cloud setup steps run `stela install`. `stela sync`, which rewrites `stela.lock` and the agent files, runs where dependencies just changed (a postinstall script, a dependency-update job) or by hand. When the lock does not match what install finds, it names each difference and exits with status 1, but still materializes what it found and never touches a committed file. `stela sync`, `stela sync --frozen` and `stela lock --check` name the differences the same way, and `stela sync` warns when a stela leaves the lock because its package is not installed.

**Why.** A hook runs in whatever state the checkout is in. In a fresh clone before `npm install`, or a Java service before its first build, no dependency is installed. A sync there resolves no dependency stelas, so it deletes their guidance from `AGENTS.md` and the rule files and drops them from `stela.lock`, without a word. Someone then commits that by accident. The package-manager model of D14 already has the answer: an install that follows the lock is a different operation from one that changes it.

**Considered.** Making `stela sync` refuse to drop a stela whose package is missing: a resolver cannot tell "not installed yet" from "removed on purpose", so it would block real removals. Running `stela sync --frozen` in hooks: it fails right after every dependency update, before anyone has synced, and it still writes the agent files.

## D16. Dependency facts come from installed packages, lock files and SBOMs, never from build files

**Decision.** A resolver reads dependencies from installed packages, lock files and CycloneDX SBOMs. It MUST read an SBOM when the workspace has one, so that every ecosystem has one standard way in. It does not interpret build files such as `pom.xml` or `build.gradle`.

**Why.** A build file is a program: its versions come from parent POMs, BOMs, plugins and properties, and reading them means guessing, in one parser per build tool. That is exactly the wrapper for a language that a protocol should not contain. An SBOM is a standard record of what the build resolved, with exact versions and transitive dependencies, and the CycloneDX plugins for Maven and Gradle, like the tools for other ecosystems, write one. Maven has no lock file and Gradle's is opt-in, so for those builds the SBOM is the answer.

**Considered.** Best-effort parsing of `pom.xml` and `build.gradle`, with "unknown" versions where the file names none: built and then removed before 0.1. Running `mvn dependency:list` or `gradle dependencies`: exact, but it runs the build, needs the network, and is too slow for a hook.

## D17. Eval assertions may name files by glob

**Decision.** An `[[assert]]` `path` may be a glob. Positive keys (`contains`, `regex`) need one matching file; negative keys (`not_contains`, `not_regex`) must hold for all of them.

**Why.** Good guidance often decides *which* file an agent writes, not only what goes in it: "add `V<next>__….sql`, never edit a merged migration" is the example in this repository. An eval for it cannot name the new file in advance without giving the answer away in the prompt.

**Considered.** A separate `glob` key: it doubles the vocabulary for one idea. Only exact paths: it pushes eval authors to put the file name in the prompt, so the eval stops testing the guidance.

## D18. Only the workspace lists `[[use]]`

**Decision.** `[[use]]` and `[[overlay]]` are honored only in the workspace stela. A used stela's own `[[use]]` is ignored, with a warning. A repository that builds on its team's and its organization's stelas lists both, the organization's first.

**Why.** Every source of guidance a repository reads is then visible in that repository's own manifest, which is what a reviewer and a security team need. Following `[[use]]` transitively needs rules for the same stela reached at two versions, for the order of stelas reached in different ways, and for cycles: the second implementation of the specification found several of its open questions there. Listing one more line is cheap.

**Considered.** Transitive `[[use]]`, where the source nearest to the workspace wins: built and then removed before 0.1.

## D19. Skills are copied where agents discover them

**Decision.** `stela sync` copies every skill that is not excluded to `.agents/skills/<name>/` (with the `agents-md` target) and `.claude/skills/<name>/` (with `claude`), marks each copy with a `.stela-generated` file, and points to `.agents/skills/` from `AGENTS.md`.

**Why.** Agents load skills by their description, from these folders. A pointer in `AGENTS.md` only works if the agent decides to follow it, and it pointed into `.stela/`, which a plain clone does not have. The copies are committed, like the rule files. `.agents/skills/` is the folder Codex, Cursor and GitHub Copilot share; Claude Code reads `.claude/skills/`. Skills with conditions (a task, paths) are copied too, because the agent's own selection by description does that job better than a static rule file can.

**Considered.** Symbolic links into `.stela/`: they break on Windows and in a clone without `.stela/`. Prefixing folder names with `stela-`: Agent Skills requires the folder to match the skill's `name`, so the marker file identifies generated folders instead.

## D20. A token budget for always-on guidance

**Decision.** `[render] budget` (default 4000 tokens) sets how much global `always` content `AGENTS.md` may inline before `stela sync` warns. With `[render] demote = true`, the least specific inscriptions become pointers until the rest fits; locked ones never do.

**Why.** Every inlined line is paid for in every agent session, and it competes for the agent's attention with the task. An organization stela grows one reasonable addition at a time; a budget makes the total visible in the pull request that crosses it. Demoting by precedence keeps the most specific guidance inline, which is also what wins when guidance conflicts (§7.6). The budget is a setting of the reference resolver, under `[render]`, not part of the protocol.

**Considered.** Counting tokens exactly: tokenizers differ between models, so an inscription's declared `tokens`, or about four characters per token, is as exact as a portable rule can be. Demoting the largest inscription first: size says nothing about importance; precedence does.

## D21. No adapters for other formats

**Decision.** A resolver reads guidance from `stela.toml` only. It does not read other formats that packages ship, such as TanStack Intent skills, Dart package skills or Next.js's bundled documentation, as stelas. A package that ships such files lists them in a `stela.toml` of its own; until then, an overlay can.

**Why.** One owner, one source ([philosophy](philosophy.md) 1): the owner of a format decides what it means, and a reader in Stela would make those decisions for it and break whenever the format changes. A package manager does not resolve another package manager's manifests either. Files in, files out (philosophy 3) is met without it: content stays in the formats it is written in, and the `stela.toml` that wraps it is a few lines, written by the package's owner. Every reader would also have been part of what each resolver must implement, against the goal of a small specification (PHILOSOPHY 6). And these tools already reach agents their own way, so reading them again would put the same text in front of an agent twice.

**Considered.** Adapters for TanStack Intent, Dart package skills and Next.js's bundled documentation, which were implemented and then removed before 0.1: they solved a bootstrap problem that overlays already solve, at the cost of coupling the specification to formats it does not own.

## D22. Secure by default, from the first version

**Decision.** A package's stela is read only if the workspace lists the package in `[trust] packages`; by default none is. A package's checks run only with tools and arguments the workspace gives (D7). Another stela's evals run only when named. Install never makes available content that differs from the lock under the same version. Git sources are fetched only over `https`, `ssh` and `file`. Content may not point outside its stela, not even through a symbolic link.

**Why.** pnpm and npm spent years taking back defaults: dependency install scripts that ran by default, and compromised releases that spread before anyone looked. Stela's equivalent is text that reaches an agent acting with the developer's permissions. With guidance read from every package by default, a compromised release could put instructions into `AGENTS.md` on the next `npm install`, before any review. Trust by name, configuration without commands, and content checked against the lock close that path from the start, when doing so breaks nobody. The rest are the same kind of door: an eval's prompt runs an agent, git's `ext::` transport runs commands, and a symbolic link in a skill folder could copy a private key into a committed directory.

**Considered.** Reading every package's stela and warning about changes: a warning arrives after the agent has read the text. Trusting packages by default and blocking known bad ones: that is what labels add on top (D24), not a substitute for a default.

## D23. Signatures are git's SSH signatures, checked against the workspace's signers

**Decision.** `[trust] signers` names an SSH allowed-signers file. With it, every git source must have its locked commit, or the annotated tag `rev` names, signed by one of those keys, or resolution fails. Dependency stelas are left to their package manager's provenance checks.

**Why.** Organization and team stelas are git repositories, and git already signs commits and tags with SSH keys, which GitHub and GitLab show as verified. An allowed-signers file is a plain text file the workspace owner commits; the check runs with git and `ssh-keygen`, which every machine that fetches a git source already has. This keeps the resolver free of dependencies (D12). Packages already have signing and provenance in their registries (npm provenance, Maven Central signatures), and Stela only reads what the package manager installed.

**Considered.** Sigstore: keyless and auditable, but verifying it needs a cryptography library, or a `cosign` binary, in every resolver. A resolver may add it later as another `[trust]` key. A DID per stela, as in atproto: it needs an identity system before it can be useful. GPG: it works with the same `git verify-commit`, but a keyring is machine state, not a reviewable file.

## D24. Labels are published by third parties, and trusted by the workspace

**Decision.** A labeler is a directory, usually a git repository, with a `labels.toml` that labels stelas by id, optionally by version range or exact digest. A workspace lists the labelers it trusts and which label values block a stela (by default, `suspicious`). Blocked stelas are excluded with the labeler's note as the reason; other labels are shown wherever the stela is.

**Why.** Guidance is text that lands in an agent's context with the developer's permissions (§10). Nobody can review every library's guidance, but a security team, a platform team or a community can review some of it and say so. Separating who labels from who decides follows atproto's labelers: anyone can label, and each workspace chooses whom to listen to. Digest-pinned labels let a reviewer vouch for exactly what they read. Labelers are locked like stelas, so a new label shows up in review.

**Considered.** A central registry of approved guidance: one gate for everyone, the opposite of D8's distributed model. Labels inside the stela itself ("verified"): a stela cannot vouch for itself.

## D25. A compatibility policy before 1.0, so that 1.0 means something

**Decision.** SPEC §11 states what may change in a minor version (additions only) and what needs a major one. A resolver resolves manifests for a newer minor of its major, ignoring what it does not know, and rejects other majors. `lock-version` changes only when old resolvers could not read a lock correctly, and a resolver never uses or overwrites a lock version it does not know. The conformance suite only grows within a major.

**Why.** A standard is adopted when adopting it is cheap and stays cheap (philosophy 7). Libraries ship stelas in packages that live for years; a manifest written for 1.0 must keep working with a 1.4 resolver, and a 1.0 resolver must not reject a library because it uses one new optional key. Writing the policy down before 1.0 lets the remaining drafts be judged against it. Refusing an unknown lock version protects the one file that records what a team reviewed.

**Considered.** Semantic versioning of the specification with patch versions: a specification has no bug fixes that change no behavior, so `MAJOR.MINOR` is enough. Rejecting newer minors: every library that adopts a new key would break every older resolver, which is exactly what makes upgrades slow.

## D26. The specification is a protocol, not a tool

**Decision.** SPEC.md has two parts: Part I says what an owner writes and where; Part II says what every resolver does with it: facts, discovery, selection, precedence, the lock file, the results of delivery, and security. Which agent files a resolver writes, its commands, its token budget and its CI integration are features of a resolver, documented with it, and `[render]` is where a workspace configures them.

**Why.** Agents can say "write your rules in this folder, and I will read them"; Stela makes the same promise for guidance: write it this way and put it here, and every conforming resolver delivers it the same way. Authors and resolver writers should be able to adopt that promise without adopting one tool. A specification that also describes one tool's features grows with every feature, and its MUSTs stop meaning "for interoperability". A second resolver, written from the specification alone before 0.1, passed the conformance suite and listed thirty places where the text was unclear; most were in rules every resolver needs, which this split leaves in the specification and states precisely.

**Considered.** A core and an optional part in one document: it still makes every reader sort one tool's features from the protocol. Making delivery fully informative: then an author could not rely on how a scoped or a conditional inscription reaches an agent, so the results of delivery stay normative and only the file layout is informative.

## D27. Text people cannot see is never delivered from outside

**Decision.** A resolver excludes an inscription of a `dependency` or `overlay` stela whose summary, instructions or skill files contain Unicode tag characters, bidirectional controls or invisible characters (SPEC §10.7), and warns about them in the workspace's own and its organization's stelas. Content of a stela can never end a generated block or add front matter keys to a rule file, and two stelas can never write the same file.

**Why.** Review is Stela's main defense: every change to guidance shows up in a pull request. Review only works on text people can see. Models read Unicode tag characters as plain letters while editors and GitHub show nothing, and bidirectional controls make text read differently from how it is displayed. Attacks of exactly this kind were shown against agent rule files in 2025, and those files are what Stela writes. These characters have no place in guidance about code, so excluding them breaks almost nothing, and doing it before the first release breaks nobody. The workspace's own stelas only get a warning, because right-to-left text needs some of these characters and the workspace reviews its own text anyway.

**Considered.** Stripping the characters and delivering the rest: it hides that someone tried, and leaves text whose meaning was crafted around them. Rejecting the whole stela: one bad file would take away a package's other guidance, and would make a release of any trusted package able to break every `stela sync`. Leaving it to labelers: they act after the fact, and a resolver can catch this on its own.
