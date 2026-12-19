# Contributing

Thank you for helping shape Stela. The project is at an early draft stage, so questions and disagreements are as valuable as code.

## Proposing a change to the protocol

1. Open an issue that describes the problem, not only the solution. Real examples from your codebase or ecosystem help most.
2. When there is rough agreement, open one pull request that changes all of these together:
   - `SPEC.md`
   - `docs/decisions.md`: add or update an entry with the reasons and the alternatives considered
   - `conformance/cases.toml`, if results change
   - the reference resolver and its tests
3. Changes that break existing manifests need a clear migration note in the pull request.

## Working on the reference resolver

The resolver lives in `impl/python` and must stay free of third-party dependencies ([decisions](docs/decisions.md) D12).

```bash
python3 -m unittest discover -s impl/python/tests -v
bin/stela resolve --help
```

Keep functions small, name things after the concepts in `SPEC.md`, and add a test for every behaviour the spec requires.

## Changing the documentation

The console examples in `README.md`, `examples/README.md` and `docs/` are checked in CI: every block whose commands start with `bin/stela`, or that has a `<!-- doctest: cwd=… -->` comment, must print exactly what it shows. When a change alters an output, regenerate the outputs instead of editing them by hand, and review the diff:

```bash
python3 scripts/check_docs.py --update
```

A block that needs a tool CI does not have, or that is shortened on purpose, gets `<!-- doctest: skip: <reason> -->`.

## Writing a resolver in another language

You are welcome to. Your resolver conforms when it passes every case in [conformance/cases.toml](conformance/cases.toml). Open an issue so we can list it.

## Contributing guides for open-source packages

Community guides for open-source packages will live in a separate repository (`tinas/stela-guides`), as ordinary stelas. Until it exists, open an issue with the package and the guidance you would like to add.

## Security issues

Please report vulnerabilities privately, as [SECURITY.md](SECURITY.md) describes, not in a public issue. A change that weakens a default in [docs/security.md](docs/security.md) needs a decision entry that says why.

## Conduct

Be kind, be specific, assume good intent. Maintainers may remove comments or contributions that are not.
