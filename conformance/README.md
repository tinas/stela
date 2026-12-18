# Conformance

`cases.toml` defines the results every Stela 0.1 resolver must produce for the workspaces in `examples/`. It is written in TOML, not in code, so that a resolver written in any language can run it.

A resolver conforms to 0.1 when:

1. for each dynamic case, it reports exactly the `active` refs, in that order, and reports every ref in `excluded` as excluded;
2. for each static case, it projects each listed ref as stated: `global`, `scoped` with exactly those globs, `conditional`, or `excluded`;
3. it rejects the invalid manifests described in `SPEC.md` (unsupported `spec`, unknown kinds without a dot, paths outside the stela, checks without a bare tool name, overriding equal or higher precedence, overriding a locked inscription).

The reference resolver runs these cases in `impl/python/tests/test_stela.py`:

```bash
python3 -m unittest discover -s impl/python/tests
```

When you change the spec in a way that changes results, change `cases.toml` in the same pull request.
