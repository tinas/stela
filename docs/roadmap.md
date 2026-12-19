# Roadmap

Version 0.1 was the first release, and 0.2, with specification draft 0.2, is next; [CHANGELOG.md](../CHANGELOG.md) says what each includes. This page lists what is still open. Reasons for changes are recorded in [decisions.md](decisions.md).

## Next

- [ ] More fact sources: `pnpm-lock.yaml`, `yarn.lock`, Gradle version catalogs, and stelas shipped in Conan packages
- [ ] Sigstore signatures, for stelas published outside git
- [ ] A public collection of community guides, `tinas/stela-guides` ([how to write a guide](writing-guidance.md#writing-a-guide-for-a-package-that-ships-none))

## 1.0

- [ ] Declare the specification stable; the compatibility policy in [SPEC.md §11](../SPEC.md#11-versioning-and-compatibility) then applies
- [ ] A resolver written by someone else that passes the conformance suite
- [ ] Libraries in at least three ecosystems shipping stelas natively
- [ ] A proposal to a neutral home for agent standards, such as the Agentic AI Foundation, which hosts AGENTS.md and Agent Skills

The last three depend on people outside this project.
