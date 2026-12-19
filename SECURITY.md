# Security policy

Stela exists to put other people's text in front of coding agents safely, so a weakness in the protocol or the reference resolver matters to everyone who uses it. Thank you for reporting one.

## Reporting a vulnerability

Report it privately on GitHub: open the repository's **Security** tab and choose **Report a vulnerability** ([direct link](https://github.com/tinas/stela/security/advisories/new)). Please do not open a public issue or pull request for it.

A good report says what a stela, a manifest or a workspace can make happen that it should not, and includes the smallest `stela.toml` and files that show it. We reply in the advisory, work on the fix there with you, and credit you in the release notes unless you prefer not to be named.

## What is in scope

- **The specification**: any rule in [SPEC.md](SPEC.md) that lets a stela run code, read or write outside itself, reach an agent without the workspace declaring it, hide text from review, or change guidance without a change to `stela.lock`.
- **The reference resolver** in `impl/python`, and its command line.
- **The GitHub Action** in `action.yml`.

Weaknesses in a coding agent or a package manager themselves belong to their projects. If Stela makes one of them worse, that is in scope.

## Supported versions

Stela is a draft (0.x). Fixes go into the next release; there are no backports before 1.0.

## How Stela is designed to be safe

[docs/security.md](docs/security.md) describes the defaults, the threats they answer, and what each workspace can add.
