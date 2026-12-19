# Questions

### Why not one good `AGENTS.md` per repository?

That is where most teams start, and for one repository it works. It stops working when the same guidance is needed in many places: the company's rules in fifty repositories, a library's usage notes in every repository that uses the library, a team's conventions in every service it owns. Then every copy has to be updated by hand, and nobody knows which copy is current. Stela keeps `AGENTS.md`, and writes it for you from guidance that has one owner and one version.

### Do agent vendors have to support Stela?

No. Stela writes the files agents already read: `AGENTS.md`, `CLAUDE.md`, `.claude/rules`, `.github/instructions`, `.cursor/rules`, and the skill folders. An agent that knows nothing about Stela gets the guidance.

### Is Stela a wrapper around my agents?

No. Nothing runs between an agent and its files: no server, no plugin, no proxy. `stela sync` reads `stela.toml` files and writes plain files, and then it is out of the way. Checks run your own linter, as itself. That is a design rule, not a phase ([philosophy](philosophy.md#3-files-in-files-out)).

### What if we stop using Stela?

Delete `stela.toml` and `stela.lock`. Everything else stays as it is, plain text that every agent keeps reading: `AGENTS.md`, `CLAUDE.md` and the rule files. Copy the guides they name from `.stela/` into the repository first, or point the files at their sources. Remove the `<!-- stela:begin -->` markers, or keep editing the files by hand. Nothing else in the repository depends on Stela.

### Is it only for JavaScript?

No. Selection runs on facts that every language has: the file's path and imports, the dependencies the build uses, and the task. Stela reads dependencies from Maven and Gradle, npm, Cargo, Go, PyPI, Dart and Conan, and from any CycloneDX SBOM. Code without a package manager, such as SQL or Terraform, is selected by path. [ecosystems.md](ecosystems.md) has the details. The resolver is written in Python, but it needs nothing from your stack.

### How is this different from Agent Skills?

Agent Skills is a format for one piece of know-how: a folder with a `SKILL.md`. Stela does not replace it; a skill is one kind of inscription. What Stela adds is everything around the format: which skills a repository gets (from its organization, its teams and the libraries it installed), which version, how a change shows up in review, and how a skill is tested.

### How is it different from an MCP server that fetches library docs?

A documentation server answers questions about a library when the agent thinks to ask. Stela puts guidance in front of the agent before it edits a file, whether or not it asks, pinned to the version the repository installed, and reviewed in the pull request that changed it. The two work well together.

### What about TanStack Intent, Dart's package skills and Next.js's bundled docs?

They are the same idea, guidance that ships with the package, each in one ecosystem and in its own format. Stela does not read those formats on their owners' behalf. A package that ships them can add a `stela.toml` that lists the same files, and every Stela workspace then gets them versioned, locked and selected ([ecosystems.md](ecosystems.md#packages-that-already-ship-skills-or-docs)).

### Can a dependency inject instructions into my agent?

That is the risk Stela is designed around, from the first version. [security.md](security.md) walks through each threat; in short:

- **Nothing is read unless you declare it.** A `[[use]]` entry with `from = "pkg:npm/@acme/*"` says whose guidance you read; nothing else gets in, not even a `stela.toml` in a folder of your own repository that no `from` names, and `stela sync` tells you which packages ship guidance you did not name.
- **No code runs.** A stela supplies text and configuration. Only your `stela.toml` names a command: another stela's check runs only a tool its `[[use]]` entry allows, found outside the workspace, with the arguments given there. A stela can never install a hook. Another stela's eval runs only if you ask for it by name.
- **Every change is reviewed.** `stela.lock` records a digest of every stela, so changed guidance shows up in the pull request, and the text itself is reviewed where it changes, in the stela's own repository. In CI, `stela sync --frozen` fails on content that changed under the same version, and `stela install` never installs it.
- **Nothing hides from review.** Guidance from outside your repository with invisible Unicode characters, which a model reads and a reviewer does not see, is not delivered.
- **You decide whom to believe.** Repositories can be required to be signed (`security.signers`), and labelers you trust can mark a stela `suspicious`, which excludes it.
- **Your rules win.** A package can only add guidance: it cannot lock or override any. Your own inscriptions come last, and every delivered section names its source.

### Why does Stela create a `.stela/` folder?

For the same reason a package manager creates `node_modules/`: guidance from outside the repository has to be readable at a stable path inside it. An agent that follows a pointer in `AGENTS.md`, such as "When the task is review: Code review checklist → `.stela/pkg-github-acme-org-stela/review.md`", needs that file on disk, and guidance inside a jar, a Go module cache or another git repository is not. `.stela/` holds the one copy of each file the generated files name, and nothing else: they name a guide and never copy its text, so every guidance text exists once. It is not committed: `stela install` rebuilds it from `stela.lock`, from a session hook or a setup step, and `.stela/cache/` keeps the git checkouts. In a clone where it has not run, nothing fails silently: `AGENTS.md` and the rule files tell the agent that a missing file under `.stela/` means the guidance is not installed, and to tell you, and `stela install --hook` names what is missing at the start of a session.

### Does it work for a single repository?

Yes. A `stela.toml` with only the repository's own inscriptions already gives you path-scoped rules for every agent from one source, a token budget, checks and evals. Add an organization or team stela when a second repository needs the same guidance.

### What about monorepos?

List each package's folder in the root's `stela.toml`: `[[use]]` with `from = "./packages/web"`. That folder's `stela.toml` writes its globs from the repository root, such as `when.paths = ["packages/web/**"]`, so its guidance loads only for its own files. A `stela.toml` that no `from` names is never read, so a folder copied in from another project cannot add guidance, or a check, with your repository's authority.

### Does it slow agents down?

Reading guidance costs nothing extra: agents read files that are already written. What costs something is always-on text, which every session pays for in tokens; `render.budget` keeps it visible. The hooks are quick, except for the checks themselves: `stela check --hook` runs only the checks that apply to the edited file, and each takes as long as the linter it runs.

### Why the name?

A stela is a stone slab carved with laws and set up in public, as Hammurabi's code was: public, fixed to a version, and placed where it applies. [decisions.md](decisions.md#d1-the-name-is-stela) has the long version.
