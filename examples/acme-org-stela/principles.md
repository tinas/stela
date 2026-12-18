# Engineering principles

- **Prove it works.** Run the code or the tests that exercise your change before you call it done. A passing type check is not proof.
- **Fix root causes.** When something breaks, find out why. Do not silence the symptom with a retry, a cast or a disabled rule.
- **Subtract before you add.** Prefer deleting code, options and abstractions over adding new ones.
- **Respect boundaries.** Talk to another module through its public interface, never through its internals.
