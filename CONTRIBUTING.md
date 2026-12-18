# Contributing

Thank you for helping shape Stela. The project is at an early draft stage, so questions and disagreements are as valuable as code.

## Proposing a change to the protocol

1. Open an issue that describes the problem, not only the solution. Real examples from your codebase or ecosystem help most.
2. When there is rough agreement, open one pull request that changes all of these together:
   - `SPEC.md`
   - `DECISIONS.md`: add or update an entry with the reasons and the alternatives considered
   - `conformance/cases.toml`, if results change
   - the reference resolver and its tests
3. Changes that break existing manifests need a clear migration note in the pull request.

## Working on the reference resolver

The resolver lives in `impl/python` and must stay free of third-party dependencies (DECISIONS.md D12).

```bash
python3 -m unittest discover -s impl/python/tests -v
bin/stela resolve --help
```

Keep functions small, name things after the concepts in `SPEC.md`, and add a test for every behaviour the spec requires.

## Writing a resolver in another language

You are welcome to. Your resolver conforms when it passes every case in [conformance/cases.toml](conformance/cases.toml). Open an issue so we can list it.

## Contributing overlays

Overlays for open-source packages will live in a separate repository (`tinas/stela-overlays`). Until it exists, open an issue with the package and the guidance you would like to add.

## Conduct

Be kind, be specific, assume good intent. Maintainers may remove comments or contributions that are not.
