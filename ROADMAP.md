# Roadmap

Stela is built in the open. This roadmap changes as we learn; the reasons for changes are recorded in [DECISIONS.md](DECISIONS.md).

## 0.1: Draft (now)

- [x] Specification draft: manifest, facts, selection, precedence, lock, rendering, checks, evals
- [x] Reference resolver in Python with no dependencies: `resolve`, `facts`, `sync`, `lock`, `check`, `eval`, `validate`
- [x] Fact extractors: npm, Maven/Gradle (including stelae shipped in jars), Cargo, Go, Conan, PyPI lock files
- [x] Renderers: `AGENTS.md`, Claude Code rules, GitHub Copilot instructions, Cursor rules
- [x] Language-neutral conformance suite and a worked multi-language example
- [ ] First real-world pilot inside one organization (UI, backend and QA teams)
- [ ] Publish `stelaproto` to PyPI

## 0.2: Make it daily-driver ready

- [ ] `stela mcp`: an MCP server that answers `resolve(file, task)`, so agents can ask for guidance live
- [ ] `stela check --changed`: run checks on the files changed since a git ref
- [ ] Skills rendering: copy skills to `.claude/skills/` and `.agents/skills/`
- [ ] Context budget: warn or demote when global `always` content exceeds a configurable token budget
- [ ] Transitive `[[use]]` with cycle detection
- [ ] PyPI ecosystem binding (where a wheel ships its stela)
- [ ] Adapters that read existing formats as stelae: TanStack Intent skills, Dart package skills, Next.js bundled docs
- [ ] GitHub Action: `stela sync` plus `stela lock --check`, and a guidance diff comment on dependency update pull requests

## 0.3: Trust at scale

- [ ] Signed stelae (Sigstore, or a DID as in atproto) and signature checks in the resolver
- [ ] Labels: third parties publish "verified", "stale" or "suspicious instruction" labels, and workspaces choose which labelers to trust
- [ ] A public overlay collection (`tinas/stela-overlays`) with contribution and review guidelines
- [ ] Eval reports that libraries can publish, for example as a README badge

## 1.0: Stable

- [ ] Stable specification with a compatibility policy
- [ ] At least two independent resolvers passing the conformance suite (for example TypeScript and Go)
- [ ] Libraries in at least three ecosystems shipping stelae natively
- [ ] Proposal to a neutral home for agent standards, such as the Agentic AI Foundation, which hosts AGENTS.md and Agent Skills
