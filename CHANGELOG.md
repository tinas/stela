# Changelog

## Unreleased

- [`stela.toml` reference](docs/stela-toml.md): every table and key, what it is for, its default, and the common errors.
- The JSON schema describes every key, shaped so that Even Better TOML shows each description on hover.
- The example manifests start with a `#:schema` line, so editors explain them.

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
