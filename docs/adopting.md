# Adopting Stela in an organization

How an organization moves from hand-kept agent files to Stela. Each step is useful on its own, so you can stop after any of them.

1. **Sort what you have.** Collect `AGENTS.md`, `CLAUDE.md`, `.cursor/rules`, `.github/instructions`, wiki pages and memory vaults, and give every piece to its owner: the library it describes, the team or organization whose rule it is, or the repository itself ([writing-guidance.md](writing-guidance.md#1-put-it-where-its-owner-is)). Usually only the last group belongs where it sits today. [examples/](../examples/README.md#where-these-notes-came-from) sorts one such `CLAUDE.md`, part by part.
2. **Create the organization stela,** tag it, and add it to every repository with `[[use]]` ([getting-started.md](getting-started.md#2-create-the-org-stela)). Rules no repository may override get `locked = true`. Rules that must always hold become checks.
3. **Move the guidance for internal libraries into the libraries,** so that it ships with the version it describes and changes in the same pull request as the code. Repositories name the organization's packages once, in `[[use]]`: `from = "pkg:npm/@your-org/*"`, before the organization's stela.
4. **Add a stela per team** (backend, frontend, QA). Repositories list it after the organization's in `[[use]]`, so the team's guidance takes precedence: the later entry wins, as in CSS.
5. **Wire it in:** `stela sync` where dependencies change, the GitHub Action (or `stela sync --frozen`) in CI, and `stela check` after each agent edit. `stela install` at session start. Maven and Gradle services without a lock file generate a CycloneDX SBOM in their build and name it in `facts.sbom` ([ecosystems.md](ecosystems.md#maven-and-gradle)).
6. **Give evals an owner.** A QA team is a natural one: small tasks with assertions, run nightly with the agents your teams use. A failing eval means some guidance is stale, and its owner gets the issue.
7. **Measure before you mandate.** Run about twenty real tasks with and without Stela, and compare eval pass rates and review findings.
8. **Give back.** Write guides for the open-source libraries you depend on, and offer them upstream as the library's own stela.

## Memory systems

Some teams keep an agent memory, such as a vault of notes that agents read and update. It works well with Stela: the memory is where knowledge is learned quickly and locally, and Stela is where it is published, versioned and tested. When a note proves generally useful, open a pull request that turns it into an inscription in the stela of whoever owns the subject, with an eval.
