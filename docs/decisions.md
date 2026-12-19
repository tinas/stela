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

**Decision.** Selection runs on a small fact model: deps, path, imports and task, one `when` key each. Ecosystem-specific code is limited to extracting those facts.

**Why.** Some languages have no package manager or import system (SQL), and some have several (C++). Facts make the protocol language-agnostic. The selection logic is the same everywhere, and supporting a new ecosystem means writing one extractor.

## D6. Render into existing agent formats instead of asking vendors to adopt

**Decision.** Resolvers write `AGENTS.md` blocks, Claude rules, Copilot instruction files and Cursor rules.

**Why.** Adoption must not depend on any vendor. EditorConfig spread through plugins long before editors supported it natively. Native support (for example via an MCP `resolve` call) can come later without changing manifests.

## D7. A stela can never run code

**Decision.** A check names a tool on `PATH`, and the files a stela ships are only ever passed to it as configuration. A check from any stela but the workspace's runs only with a tool that the `checks` of its `[[use]]` entry list (D28, D31), and with the arguments the workspace gives there, never its own. A stela can never install a hook.

**Why.** Package install scripts showed what happens when installing a dependency can run code. Hooks shipped by dependencies would repeat that at a worse moment: while an agent acts with the developer's permissions. Allowing a tool is not enough, because the arguments are part of the command: a package that could pass `--output ~/.bashrc` to an allowed linter could write files. A package supplies configuration; the workspace owns the command line. Deterministic enforcement stays possible through linters that read configuration. For the same reason, another stela's check never runs a program found inside the workspace: `node_modules/.bin` and virtual environments are where installed packages put programs, and one named `semgrep` would otherwise run in place of the real one, with a package manager that blocks install scripts or not. Tools are looked up only in absolute `PATH` directories, never in the current directory.

## D8. Overlays follow the DefinitelyTyped model

*Superseded in spec 0.2 by D35: a guide for a package that ships none is an ordinary stela.*

**Decision.** Packages that do not ship a stela can be described by an overlay stela. An overlay is ignored once the package ships its own and the workspace reads it.

**Why.** Standards that wait for every author to adopt them never start. TypeScript solved the same problem with community type packages that later moved into the libraries themselves. Overlay refs use the package's own purl, so they stay stable through that move.

## D9. Precedence is by source, overrides are explicit

*Spec 0.2 replaced the order by source with the order of declaration (D29). Overrides stay explicit.*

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

*Spec 0.2 keeps this, and makes `.stela/` hold only the files that delivered parts name, each text once (D36).*

**Decision.** `.stela/` holds the materialized copies of other stelas and is not committed by default. `stela.lock` is committed and is an input: `stela sync` stays on the locked commit of each git source until `rev` changes or `stela update` runs, and `stela sync --frozen` fails in CI when the lock is stale. The generated agent files are committed; they reference `.stela/` the way code references installed packages. A workspace can set `[render] vendor = true` to commit `.stela/` as well.

**Why.** This is the model every package manager already teaches: `package.json`, `pnpm-lock.yaml` and `node_modules` map to `stela.toml`, `stela.lock` and `.stela/`. With the lock as an input, a moved tag or changed content cannot silently change what agents read; it shows up as a lock change in review. Always-on guidance is inlined in committed files, so it reaches agents from a plain clone. That includes path-scoped rules for agents that read only `AGENTS.md`, such as Codex: `AGENTS.md` points them to the committed rule file that holds the text, not to `.stela/`. Linked guidance needs a sync or an install, as packages do: a sync from a postinstall script or by hand, an install from a session-start hook or a cloud agent's setup step (D15). Where `AGENTS.md` points into `.stela/`, it says to run `stela install` if the file is missing, so an agent in a clone without it knows why and what to do.

**Considered.** Committing `.stela/` by default, as Go's `vendor/` and Yarn's Zero-Installs do. It removes the install step, but it puts copies of every library's guidance into each repository, and it made the lock look redundant. It stays available as the `vendor` option.

## D15. Hooks install; they never sync

**Decision.** `stela install` rebuilds `.stela/` from `stela.lock` and writes nothing else, like `npm ci` or `pnpm install --frozen-lockfile`. Session-start hooks and cloud setup steps run `stela install`. `stela sync`, which rewrites `stela.lock` and the agent files, runs where dependencies just changed (a postinstall script, a dependency-update job) or by hand. When the lock does not match what install finds, it names each difference and exits with status 1, but still materializes what it found and never touches a committed file. `stela sync`, `stela sync --frozen` and `stela lock --check` name the differences the same way, and `stela sync` warns when a stela leaves the lock because its package is not installed.

**Why.** A hook runs in whatever state the checkout is in. In a fresh clone before `npm install`, or a Java service before its first build, no dependency is installed. A sync there resolves no dependency stelas, so it deletes their guidance from `AGENTS.md` and the rule files and drops them from `stela.lock`, without a word. Someone then commits that by accident. The package-manager model of D14 already has the answer: an install that follows the lock is a different operation from one that changes it.

**Considered.** Making `stela sync` refuse to drop a stela whose package is missing: a resolver cannot tell "not installed yet" from "removed on purpose", so it would block real removals. Running `stela sync --frozen` in hooks: it fails right after every dependency update, before anyone has synced, and it still writes the agent files.

## D16. Dependency facts come from installed packages, lock files and SBOMs, never from build files

**Decision.** A resolver reads dependencies from installed packages, lock files and CycloneDX SBOMs. It MUST read the SBOMs that `facts.sbom` lists, so that every ecosystem has one standard way in; since spec 0.2 it looks for no SBOM by file name (D29). It does not interpret build files such as `pom.xml` or `build.gradle`.

**Why.** A build file is a program: its versions come from parent POMs, BOMs, plugins and properties, and reading them means guessing, in one parser per build tool. That is exactly the wrapper for a language that a protocol should not contain. An SBOM is a standard record of what the build resolved, with exact versions and transitive dependencies, and the CycloneDX plugins for Maven and Gradle, like the tools for other ecosystems, write one. Maven has no lock file and Gradle's is opt-in, so for those builds the SBOM is the answer.

**Considered.** Best-effort parsing of `pom.xml` and `build.gradle`, with "unknown" versions where the file names none: built and then removed before 0.1. Running `mvn dependency:list` or `gradle dependencies`: exact, but it runs the build, needs the network, and is too slow for a hook.

## D17. Eval assertions may name files by glob

**Decision.** An `[[assert]]` `path` may be a glob. Positive keys (`contains`, `regex`) need one matching file; negative keys (`not-contains`, `not-regex`) must hold for all of them.

**Why.** Good guidance often decides *which* file an agent writes, not only what goes in it: "add `V<next>__….sql`, never edit a merged migration" is the example in this repository. An eval for it cannot name the new file in advance without giving the answer away in the prompt.

**Considered.** A separate `glob` key: it doubles the vocabulary for one idea. Only exact paths: it pushes eval authors to put the file name in the prompt, so the eval stops testing the guidance.

## D18. Only the workspace lists `[[use]]`

**Decision.** `[[use]]` is honored only in the workspace stela. A used stela's own `[[use]]` is ignored, without a warning, like the rest of the half of a `stela.toml` that says how its own repository reads guidance (SPEC §4.1). A repository that builds on its team's and its organization's stelas lists both, the organization's first.

**Why.** Every source of guidance a repository reads is then visible in that repository's own manifest, which is what a reviewer and a security team need. Following `[[use]]` transitively needs rules for the same stela reached at two versions, for the order of stelas reached in different ways, and for cycles: the second implementation of the specification found several of its open questions there. Listing one more line is cheap.

**Considered.** Transitive `[[use]]`, where the source nearest to the workspace wins: built and then removed before 0.1.

## D19. Skills are copied where agents discover them

**Decision.** `stela sync` copies every skill that is not excluded to `.agents/skills/<name>/` (with the `agents-md` target) and `.claude/skills/<name>/` (with `claude`), marks each copy with a `.stela-generated` file, and points to `.agents/skills/` from `AGENTS.md`.

**Why.** Agents load skills by their description, from these folders. A pointer in `AGENTS.md` only works if the agent decides to follow it. The copies are committed, like the rule files. `.agents/skills/` is the folder Codex, Cursor and GitHub Copilot share; Claude Code reads `.claude/skills/`. Skills with conditions (a task, paths) are copied too, because the agent's own selection by description does that job better than a static rule file can.

**Considered.** Symbolic links into `.stela/`: they break on Windows and in a clone without `.stela/`. Prefixing folder names with `stela-`: Agent Skills requires the folder to match the skill's `name`, so the marker file identifies generated folders instead.

## D20. A token budget for always-on guidance

**Decision.** `render.budget` (default 4000 tokens) sets how much global `always` guidance agents may be told to read before any task before `stela sync` warns. With `render.demote = true`, the least specific inscriptions become pointers until the rest fits; locked ones never do.

**Why.** Every always-on line is paid for in every agent session, and it competes for the agent's attention with the task. An organization stela grows one reasonable addition at a time; a budget makes the total visible in the pull request that crosses it. Demoting by precedence keeps the most specific guidance inline, which is also what wins when guidance conflicts (§7.6). Since spec 0.2, `render.budget` and `render.demote` are defined in the specification (SPEC §4.2), so that a manifest means the same to every resolver.

**Considered.** Counting tokens exactly: tokenizers differ between models, so an inscription's declared `tokens`, or about four characters per token, is as exact as a portable rule can be. Demoting the largest inscription first: size says nothing about importance; precedence does.

## D21. No adapters for other formats

**Decision.** A resolver reads guidance from `stela.toml` only. It does not read other formats that packages ship, such as TanStack Intent skills, Dart package skills or Next.js's bundled documentation, as stelas. A package that ships such files lists them in a `stela.toml` of its own; until then, an overlay can.

**Why.** One owner, one source ([philosophy](philosophy.md) 1): the owner of a format decides what it means, and a reader in Stela would make those decisions for it and break whenever the format changes. A package manager does not resolve another package manager's manifests either. Files in, files out (philosophy 3) is met without it: content stays in the formats it is written in, and the `stela.toml` that wraps it is a few lines, written by the package's owner. Every reader would also have been part of what each resolver must implement, against the goal of a small specification (PHILOSOPHY 6). And these tools already reach agents their own way, so reading them again would put the same text in front of an agent twice.

**Considered.** Adapters for TanStack Intent, Dart package skills and Next.js's bundled documentation, which were implemented and then removed before 0.1: they solved a bootstrap problem that overlays already solve, at the cost of coupling the specification to formats it does not own.

## D22. Secure by default, from the first version

**Decision.** A package's stela is read only if a `from` in the workspace's `[[use]]` names the package; by default none is. Another stela's checks run only with tools and arguments the workspace gives (D7, D31). Another stela's evals run only when named. CI's frozen mode fails on content that differs from the lock under the same version, and `stela install` never makes it available. Repositories are fetched only over `https`, `ssh` and `file`. Content may not point outside its stela, not even through a symbolic link.

**Why.** pnpm and npm spent years taking back defaults: dependency install scripts that ran by default, and compromised releases that spread before anyone looked. Stela's equivalent is text that reaches an agent acting with the developer's permissions. With guidance read from every package by default, a compromised release could put instructions into `AGENTS.md` on the next `npm install`, before any review. Trust by name, configuration without commands, and content checked against the lock close that path from the start, when doing so breaks nobody. The rest are the same kind of door: an eval's prompt runs an agent, git's `ext::` transport runs commands, and a symbolic link in a skill folder could copy a private key into a committed directory.

**Considered.** Reading every package's stela and warning about changes: a warning arrives after the agent has read the text. Trusting packages by default and blocking known bad ones: that is what labels add on top (D24), not a substitute for a default.

## D23. Signatures are git's SSH signatures, checked against the workspace's signers

**Decision.** `security.signers` names an SSH allowed-signers file. With it, every repository in `[[use]]` must have its locked commit, or the annotated tag its `from` names, signed by one of those keys, or resolution fails. Packages' stelas are left to their package manager's provenance checks.

**Why.** Organization and team stelas are git repositories, and git already signs commits and tags with SSH keys, which GitHub and GitLab show as verified. An allowed-signers file is a plain text file the workspace owner commits; the check runs with git and `ssh-keygen`, which every machine that fetches a git source already has. This keeps the resolver free of dependencies (D12). Packages already have signing and provenance in their registries (npm provenance, Maven Central signatures), and Stela only reads what the package manager installed.

**Considered.** Sigstore: keyless and auditable, but verifying it needs a cryptography library, or a `cosign` binary, in every resolver. A later version may add it as another `security` key. A DID per stela, as in atproto: it needs an identity system before it can be useful. GPG: it works with the same `git verify-commit`, but a keyring is machine state, not a reviewable file.

## D24. Labels are published by third parties, and trusted by the workspace

**Decision.** A labeler is a `[[use]]` source, usually a git repository, whose `stela.toml` declares `[[label]]` tables that label stelas by id, optionally by version range or exact digest (D28). A workspace lists the labelers it trusts and which label values block a stela (by default, `suspicious`). Blocked stelas are excluded with the labeler's note as the reason; other labels are shown wherever the stela is.

**Why.** Guidance is text that lands in an agent's context with the developer's permissions (§10). Nobody can review every library's guidance, but a security team, a platform team or a community can review some of it and say so. Separating who labels from who decides follows atproto's labelers: anyone can label, and each workspace chooses whom to listen to. Digest-pinned labels let a reviewer vouch for exactly what they read. Labelers are locked like stelas, so a new label shows up in review.

**Considered.** A central registry of approved guidance: one gate for everyone, the opposite of D8's distributed model. Labels inside the stela itself ("verified"): a stela cannot vouch for itself.

## D25. A compatibility policy before 1.0, so that 1.0 means something

**Decision.** SPEC §11 states what may change in a minor version (additions only) and what needs a major one. A resolver resolves manifests for a newer minor of its major, ignoring what it does not know, and rejects other majors. `lock-version` changes only when old resolvers could not read a lock correctly, and a resolver never uses or overwrites a lock version it does not know. The conformance suite only grows within a major.

**Why.** A standard is adopted when adopting it is cheap and stays cheap (philosophy 7). Libraries ship stelas in packages that live for years; a manifest written for 1.0 must keep working with a 1.4 resolver, and a 1.0 resolver must not reject a library because it uses one new optional key. Writing the policy down before 1.0 lets the remaining drafts be judged against it. Refusing an unknown lock version protects the one file that records what a team reviewed.

**Considered.** Semantic versioning of the specification with patch versions: a specification has no bug fixes that change no behavior, so `MAJOR.MINOR` is enough. Rejecting newer minors: every library that adopts a new key would break every older resolver, which is exactly what makes upgrades slow.

## D26. The specification is a protocol, not a tool

**Decision.** SPEC.md has two parts: Part I says what an owner writes and where; Part II says what every resolver does with it: facts, discovery, selection, precedence, the lock file, the results of delivery, and security. Which agent files a resolver writes, its commands and its CI integration are features of a resolver, documented with it. The keys of `[render]` are defined in the specification (SPEC §4.2), so that a manifest means the same to every resolver.

**Why.** Agents can say "write your rules in this folder, and I will read them"; Stela makes the same promise for guidance: write it this way and put it here, and every conforming resolver delivers it the same way. Authors and resolver writers should be able to adopt that promise without adopting one tool. A specification that also describes one tool's features grows with every feature, and its MUSTs stop meaning "for interoperability". A second resolver, written from the specification alone before 0.1, passed the conformance suite and listed thirty places where the text was unclear; most were in rules every resolver needs, which this split leaves in the specification and states precisely.

**Considered.** A core and an optional part in one document: it still makes every reader sort one tool's features from the protocol. Making delivery fully informative: then an author could not rely on how a scoped or a conditional inscription reaches an agent, so the results of delivery stay normative and only the file layout is informative.

## D27. Text people cannot see is never delivered from outside

**Decision.** A resolver excludes an inscription of any stela but the workspace's whose description, instructions or skill files contain Unicode tag characters, bidirectional controls or invisible characters (SPEC §10.7), and warns about them in the workspace's own stela. Content of a stela can never end a generated block or add front matter keys to a rule file, and two stelas can never write the same file.

**Why.** Review is Stela's main defense: every change to guidance shows up in a pull request. Review only works on text people can see. Models read Unicode tag characters as plain letters while editors and GitHub show nothing, and bidirectional controls make text read differently from how it is displayed. Attacks of exactly this kind were shown against agent rule files in 2025, and those files are what Stela writes. These characters have no place in guidance about code, so excluding them breaks almost nothing, and doing it before the first release breaks nobody. The workspace's own stela only gets a warning, because right-to-left text needs some of these characters and the workspace reviews its own text anyway. Spec 0.1 also only warned for organization and team stelas; spec 0.2 treats every stela the workspace did not write alike (D31).

**Considered.** Stripping the characters and delivering the rest: it hides that someone tried, and leaves text whose meaning was crafted around them. Rejecting the whole stela: one bad file would take away a package's other guidance, and would make a release of any trusted package able to break every `stela sync`. Leaving it to labelers: they act after the fact, and a resolver can catch this on its own.

## D28. Three tables: who, what, and whose (spec 0.2)

**Decision.** A `stela.toml` is built from three tables. `[stela]` says who the stela is, `[[inscription]]` what it knows, and `[[use]]` whose guidance a workspace reads. Spec 0.1's `[[overlay]]`, `[trust] packages`, `[checks.allow]` and `[[labeler]]` are folded into `[[use]]`:

- an entry names one source with `from`: a repository, installed packages, or a folder (D30);
- a repository or directory must have a `stela.toml` at its root, which declares everything it provides: its own guidance and its labels in `[[label]]` tables (D35 later removed the overlays it could list);
- each entry may list, in `checks`, the tools its stelas' checks may run.

The rest moves to optional tables: `[security]` (signers and blocked labels), `[facts]` and `[render]`. An inscription needs only `path`:

- `id` defaults to the file name;
- `kind` defaults to `skill` for a directory and `instructions` for a file;
- `load` defaults to `always`;
- `render.agents` defaults to every agent.

A 0.2 manifest that still has a removed table is an error that says where its content went.

**Why.** A standard is learned from its first file, and most of the people who write one want two things: to write down what they know, and to read what others publish. Spec 0.1 split the second into four tables by how a resolver finds guidance (a git repository, a collection of overlays, an installed package, a labeler), so a first-time user had to learn that taxonomy before writing a line: "is this a use or an overlay?". The consumer does not need to know: a repository says what it provides in its own manifest, as a package's `package.json` declares its workspaces and commands, and a GitHub Action's `action.yml` how it runs. One file per source also keeps review simple: what a source provides is in one place, pinned by one digest in `stela.lock`. Moving check allow-lists onto the entry that brings the checks is also finer-grained than one global list: a workspace can let its own packages run Semgrep while a community source runs nothing. The defaults follow what agents already do with their own rule files: a rule with no paths loads everywhere, one with paths only for those files, and every agent gets it. With them, an organization's thirtieth service has the same ten-line `stela.toml` as its first, apart from its id.

**Considered.** Keeping the tables and documenting them better: the cost is in the choice, not in the reading. Inferring what a source provides from the files it contains (a root `stela.toml`, any `stela.toml` with `describes`, a `labels.toml`): built and then removed before 0.2, because a source then had no single file that says what it is, and a second file format for labels was one more thing to learn. A keyed table of sources (`[use.org]`), as in Cargo's `[dependencies]`: TOML tables have no order, and precedence between an organization's and a team's stela needs one. Inferring `check` and `eval` from `tool` and `covers`: one more rule to learn for kinds that are written rarely and deliberately, so they stay explicit. Keeping `load = "on-demand"` as the default: it differed from every agent's own rule files, so the first note people wrote was not inlined where they expected it; the budget warning (D20) keeps always-on text in check. Supporting 0.1 manifests next to 0.2: nothing outside this repository used 0.1, so a clear error is cheaper than two code paths.

## D29. Everything is declared, like CSS

**Decision.** A resolver reads only what is declared: the workspace's `stela.toml`, the sources its `[[use]]` entries name, and what each source's `stela.toml` lists. Precedence is the order of declaration: later `[[use]]` entries win, and the workspace's own inscriptions come last. A package's stela only adds guidance: it cannot `override` or `lock`. Spec 0.1's nested workspace stelas, found in any subdirectory, and its fixed order by kind of source (overlay < dependency < use < workspace < nested) are gone, and so are SBOMs found by file name.

**Why.** In CSS, a page links its stylesheets in order and the later one wins; nothing applies because of where a file sits. Stela had three ordering rules at once (by kind of source, by `[[use]]` order, by folder depth) and one discovery rule that read any `stela.toml` under the workspace. That rule gave meaning to location: a folder copied from another project, or a git submodule, with its own `stela.toml` became guidance with the workspace's authority, higher than the organization's, and its checks ran with its own arguments. The reference resolver ran a shell command from such a folder after every agent edit. Declaring each source closes that, and a monorepo keeps what it had: `[[use]] from = "./packages/web"`, with globs written from the root. One order also lets a workspace say what it means, such as a team's conventions after a library's guide, instead of inheriting a fixed rank.

`stela validate` follows the same rule: it does not guess what a manifest is for from its contents, but checks it for every role it can have.

**Considered.** Listing nested stelas in the root (`members = ["packages/*"]`): it keeps a second kind of stela with its own glob rule, where a folder source already does the job. Keeping the order by kind and fixing only discovery: three rules stay three. Letting packages override, now that their place is declared: a package is third-party text, so it may add guidance but never take guidance away.

## D30. One key names every source: `from`

**Decision.** A `[[use]]` entry names one source with `from`: a repository's purl with the tag or commit after `@` (`pkg:github/acme/org-stela@v3.1.0`), installed packages by purl or prefix (`pkg:npm/@acme/*`), or a folder (`./`, `../`). A repository's address comes from its purl; the purl qualifiers `repository_url` and `vcs_url` name another host or address. A repository's stela's `id` must be the purl that names it. `[stela] version` is gone: a repository's version is its tag, and a package's is the installed version.

**Why.** Spec 0.2's first draft had three forms, `git` with `rev`, `path` and `packages`, which mixed two questions, "where is it?" and "which packages do I trust?", and used URLs where everything else in Stela is a purl (D3). With `from`, a stela is called by the same name in `[[use]]`, in `overrides` and in labels, and one entry is one place in the order (a list of packages in one entry had no order of its own). The version key could disagree with the tag; the resolver had started warning about that, which treated a symptom. How a machine reaches a host, such as `ssh` instead of `https`, is git's configuration (`url.<base>.insteadOf`), as it is for Go modules, not something every manifest repeats.

**Considered.** Keeping `git` URLs: a second naming scheme, and a transport choice in every manifest. GitHub Actions' `owner/repo@ref`: familiar, but it names only GitHub. Separate tables for repositories and packages: the split that D28 removed.

## D31. Only the workspace's stela.toml runs commands

**Decision.** A check from any stela but the workspace's runs only if the `checks` of the `[[use]]` entry that brought it list its tool, and then with the arguments given there. Organization and team stelas are no exception.

**Why.** Spec 0.1 trusted a stela by its kind: checks of `use` stelas ran with their own arguments, checks of packages and overlays needed the workspace's allow-list. But the kind depends on where the text sits in a source, which its author decides. A community overlay repository's overlays were held to the allow-list, while a check in the same repository's root `stela.toml` ran `sh -c` with its own arguments. With one rule, G5 holds as written: only a file the workspace owns can make a command run. The cost is one `checks.<tool>` line on the organization's and the team's entries.

**Considered.** Trusting sources that `security.signers` verifies: a signature says who wrote it, not that the workspace wants to run it.

## D32. `.stela/` is committed

*Superseded by D36, in the same draft: `.stela/` is not committed, and holds only the files that delivered parts name.*

**Decision.** `.stela/<slug>/` holds copies of the files other stelas deliver and is committed; only `.stela/cache/`, which holds git checkouts, is not. `stela install`, session-start hooks and the `vendor` option are gone. This replaces D14 and D15.

**Why.** Agents do not run install steps. An agent that reads only `AGENTS.md`, such as Codex in a fresh clone, met pointers into a folder that did not exist until a hook or a setup step ran `stela install`, and many setups have neither. The rest of what agents read was already committed: always-on text in `AGENTS.md` and the rule files, skills in their folders (D19). One rule now covers all of it: everything an agent reads is in the repository. Review gets better too: a change to linked guidance shows up as text in the pull request, not only as a new digest in `stela.lock`.

**Considered.** Pointing `AGENTS.md` at the committed rule files where they hold the text: done and then replaced, because on-demand and conditional guidance still had nowhere to be. Keeping `.stela/` uncommitted and documenting the hooks better: it depends on every agent's setup, which Stela does not control.

## D33. One name for one meaning, in TOML

**Decision.** Every key means one thing, and the documentation names keys by their dotted path, which is itself valid TOML (`render.agents`, `security.signers`). Spec 0.2 renamed what meant two things: `summary` became `description`, as in `[stela]`; `[render] targets` became `render.agents`, because a target is the file an agent works on; a label's `stela` key became `about`; `stela.lock`'s `[[stela]]` became `[[source]]`; the `dependency` kind of source became `package`; and eval assertions use kebab-case (`not-contains`). `when.langs`, an alias for globs with a language list in the specification, gave way to `when.paths`; `when.imported` and `scope = "import"` became `when.imports`. Manifests stay TOML (D2).

**Why.** People new to TOML read `[render]`, `[[use]]` and `[render] targets` as three syntaxes, and a key with two meanings is learned twice. TOML stays because Stela's own values are where YAML goes wrong: in a YAML parser, `spec: 0.10` reads as `0.1`, `{path}` becomes a mapping, a glob such as `**/*.vue` does not parse, and `no` becomes `false`.

**Considered.** YAML and JSON (D2). Keeping `when.langs` for brevity: it needed a registry in the specification, a pull request for every new language, and it quietly matched `.vue` files for `ts`.

## D34. A package's release never stops resolution

**Decision.** A package's stela that a resolver cannot read, such as one written for a specification version it does not support, is left out with a warning, and the rest of the workspace resolves. A repository's or folder's stela with the same problem is an error.

**Why.** Each stela carries its own `spec`, and packages update on their own schedule, often through a bot's pull request. If one library's new release, with a manifest this resolver cannot read, failed every `stela sync`, any trusted package could stop all guidance from reaching a team, which D27 already refused for hidden text. Leaving it out is safe: nothing of it is delivered, the warning says why, and `stela sync --frozen` names the difference in CI. Repositories and folders are different: the workspace pinned them itself, so a problem there shows the moment it changes the pin, and an error is the clearer answer.

**Considered.** Failing, as for every other manifest: one package could break everyone's sync. Reading what it can of a newer manifest: before 1.0 any version may change meaning, so the result could be wrong guidance, which is worse than none.

## D35. A guide for a package is an ordinary stela

**Decision.** Spec 0.2 has no overlays. Guidance about a package, written by someone other than its author, is an ordinary stela, in an organization's repository or a community one: each inscription selects its package and versions with `when.imports` or `when.deps`, such as `when.imports = [{ purl = "pkg:npm/@tanstack/vue-query", versions = ">=5|<6" }]`. `[stela] describes`, `versions` and `overlays`, the `overlay` kind of source, and its rules for choosing one overlay per package are gone. This replaces D8.

**Why.** Once `when` could name a package and its versions, an overlay did what any stela can do, with a vocabulary of its own: a folder per major version, a `stela.toml` per folder, a list of folders in the source, a rule that the overlay declared last applies, and a rule that a package's own stela silently replaces it. That last rule was implicit, against D29: guidance appeared or disappeared because of something no manifest said. A team's guide for AG Grid, written in its own stela with `when.imports`, already behaved exactly like an overlay without being one. With one concept fewer, a guide is written the way everything else is, and when a package starts shipping its own stela, the guide's owner narrows `versions` or the workspace drops the entry, where a reviewer sees it.

**Considered.** Renaming overlays to "guides" and keeping the mechanism: a clearer word for a concept that did not need to exist. Keeping the replacement rule alone: it is the part that was implicit. Keeping refs on the package's purl so that `overrides` survive the move into the package: a ref now names who wrote the text, which is more honest, and the move is one line in the overriding stela.

## D36. Each guidance text exists once; delivered files only name it

**Decision.** A guidance text exists once in the workspace: a repository's own file where it is, another stela's file in `.stela/<slug>/`. The files agents read are a manifest: the `AGENTS.md` block names every inscription with its condition and location, global `always` ones as `@path` imports, and each rule file names the file to read before editing what its globs match. `.stela/` holds exactly the files these name, is not committed, and is rebuilt by `stela install` or `stela sync`, as `node_modules` is. Checks read their configuration where it is, and skills stay in the folders where agents discover them. This replaces D32.

**Why.** Stela exists to stop the same guidance being copied by hand into fifty repositories and four formats. It then copied the text itself: into `AGENTS.md`, into a rule file for each of three agents, and into `.stela/`. In the example dashboard, one Vue guide was in the repository four times, and 7 of the 13 files in `.stela/` were never read by any agent. A standard against duplication cannot duplicate. Naming a file instead of copying it costs one read for the agent; `@path` imports remove even that where an agent supports them: Claude Code expands them in `CLAUDE.md`, which imports `AGENTS.md`, and GitHub Copilot's CLI in `AGENTS.md`. The install step that D32 removed is acceptable: a session-start hook or a setup step runs it, as `npm ci` runs for code.

**Considered.** Committing `.stela/` (D32): no install step, but copies of every library's guidance in each repository, next to the copies in the rule files. Delivering conditional guidance as skills: no `.stela/`, but two committed copies of each, one per skill folder. Importing files into rule files: Copilot's `.instructions.md` cannot include a file, and imports in Claude's rule files are not documented. A text change in another stela no longer shows in the pull request of a repository that uses it, only as a new commit, version or digest in `stela.lock`; the text itself is reviewed where it changes, in the stela's own repository.

## D37. One schema URL per spec version, kept for good

**Decision.** The JSON schemas of each spec version have a folder of their own, `schema/<spec>/stela.schema.json` and `schema/<spec>/stela-lock.schema.json`, and stay there. A `stela.toml`'s `#:schema` line names the folder of the `spec` it declares, as the examples and the documentation do. While a spec is a draft, its schema changes with it; once the spec is final, its schema only describes keys better and never rejects a manifest it accepted. The unversioned `schema/stela.schema.json` and `schema/stela-lock.schema.json` are spec 0.1's and do not change again: the schema `main` served before 0.2, which accepts the same manifests as 0.1.0's and adds the descriptions editors show on hover.

**Why.** Every manifest pointed to one URL on `main`, so spec 0.2 made every 0.1 manifest show errors in the editor, and 0.3 would have done the same to 0.2. Editors also keep a copy of the schema they fetched (Even Better TOML stores one), so a change behind the same URL reaches each person at a different time. A new spec's new URL is fetched fresh, and an old manifest's cached schema stays right. The unversioned URL is the one 0.1.0 documented, for 0.1 manifests, so it stays 0.1's. 0.2.0-alpha.1, a pre-release that is not on PyPI, documented it too; its manifests change one line. Serving the latest spec there would repeat the break at every release.

**Considered.** Keeping the unversioned URL as the latest spec: it works for the newest spec and breaks the one before, every time. One schema that applies 0.1's or 0.2's rules by `spec`, with `if`/`then`: one URL for every manifest, but one more copy of every schema, growing with each spec. URLs at a release tag (`…/v0.1.0/schema/…`): already fixed, but a tag is a release, not a spec, a draft's mistakes would be frozen with it, and v0.1.0's schema has none of the descriptions editors show on hover. Deleting the unversioned files: every link 0.1.0 documented would break.

## D38. Missing guidance is never silent

**Decision.** Where the files agents read name a file under `.stela/`, the `AGENTS.md` block and each such rule file also say that a missing file means Stela's guidance is not installed, and that the agent should tell the user and suggest `stela install`. `stela install --hook`, for a session-start hook, always exits with status 0 and prints, for the agent, only the files that are still missing and why; `stela install` names them too, and exits with status 1.

**Why.** D36 made `.stela/` an install step, and a fresh clone has none of it. In the example dashboard, all seven files that `AGENTS.md` and the rule files point to in `.stela/` were missing, the organization's always-on principles among them, and nothing said so: the documented hook did nothing where Stela was not installed, its errors went to standard error, which Claude Code does not give the agent, and CI rebuilds `.stela/` itself. Java services have no `postinstall` script, and Codex, Cursor and Copilot have no session hook in the setup we document, so this is the common case, not the rare one. A pointer that says what its absence means works in every agent and costs one sentence; D14 had this sentence, and D32 lost it.

**Considered.** Committing `.stela/` again (D32): no install step, but the copies D36 removed. Pointing at the package's own files, such as `node_modules/@acme/ui-kit/agents/index.md`: no install step for npm, but nothing checks that content against `stela.lock`, and a jar, a Go module cache or another repository has no such path. Warning in `stela resolve`: it answers what applies, not what is installed, and an agent that never runs it would still not know.

## D39. A guide, not an inscription

**Decision.** One unit of guidance in a stela, instructions, a skill, a check or an eval, is a `[[guide]]` table. 0.2.0-alpha.1 called it `[[inscription]]`; a manifest that still does is refused with the new name, and nothing else in it changes. `stela.lock` lists each stela's `guides`. Stela keeps one word of its own, *stela*: the name of the protocol and of its manifest.

**Why.** Explaining Stela to people who had never heard of it, *inscription* was the one word that needed a translation before anything else could be said: "a note, which Stela calls an inscription". A standard is learned from its first file, and every word in it that is not plain English is one more thing to look up. *Stela* is a name, like Cargo or npm; the parts inside it should say what they are. *Guide* is the word the documentation already used for one unit ("the ui-kit guide", "they name a guide and never copy its text"), and the word teams use for what they write.

**Considered.** `[[guidance]]`: accurate, but uncountable, so one of them is "a piece of guidance". `[[note]]` and `[[rule]]`: a skill is not a rule, and a check is not a note. One table per kind (`[[guide]]`, `[[check]]`, `[[eval]]`): `kind` would mostly go, but the first file would have two more tables, and one ordered list of guidance would be split in two. Keeping `inscription` until 0.2.0: alpha.1 is a pre-release that is not on PyPI, and a rename only gets more expensive.

## D40. A source's checks say how to let them run

**Decision.** When a source has checks for a tool that its `[[use]]` entry does not list, `stela sync` and `stela resolve` warn once, with the line to add (`checks.<tool> = [...]`) and the arguments the source suggests, and `stela check` says the same where it skips one. `checks = {}` on an entry says that its checks are skipped on purpose, and silences the warning.

**Why.** Only the workspace names a command (D7, D31), so every check from an organization or a package needs a `checks.<tool>` line on the entry that brings it. Explaining it to newcomers, that line read as an incantation: copied from an example without knowing why, or left out, and then the organization's checks were skipped with nothing said until someone ran `stela check`. The rule stays; the resolver now writes the line for a person to read and add.

**Considered.** Running a source's own `args` once its tool is listed: no line to write, but a package would choose the command line again, such as Semgrep's `--autofix` or `--output`. One workspace table of tool commands: one line instead of one per entry, but a fourth table in the first file, and the split that D28 removed. Built-in arguments for well-known tools: one tool's features in the specification.
