# Releasing FireHub

FireHub uses [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html) strictly. This page explains how versions are chosen and checked. Contributors don't need to do anything here: maintainers add version labels and publish releases.

## Version format

Every release tag is `v` followed by a SemVer 2.0.0 version:

- `vMAJOR.MINOR.PATCH`, with no leading zeros, for example `v0.1.0` or `v1.4.2`
- optionally a pre-release after a hyphen, for example `v1.0.0-rc.1` or `v2.0.0-beta.2`
- optionally build metadata after a plus sign, for example `v1.0.0+build.5` (it doesn't count when comparing versions)

Each release must be higher than every earlier release, using SemVer's order (`v1.0.0-rc.1` comes before `v1.0.0`). A release with a pre-release part must be marked as a pre-release on GitHub, and only those may be.

## What each number means

- **MAJOR** goes up for a change that breaks something people rely on, such as removing a feature or changing how data is stored or exchanged.
- **MINOR** goes up for a new feature that doesn't break anything.
- **PATCH** goes up for a fix or any other change that doesn't add a feature, such as docs or tooling.

### Before 1.0.0

FireHub is in early development, so versions start at `v0.1.0`. While the major number is `0`, anything may change, as SemVer allows. A breaking change raises the minor number (`v0.4.2` becomes `v0.5.0`) rather than going to `v1.0.0`. Going to `v1.0.0` is a decision the maintainer makes by hand, by changing the version on the release draft.

## Version labels

Each pull request needs exactly one of these labels before it is merged. A maintainer adds it while reviewing, and the **Version label** check fails until then.

| Label | Use it for |
| --- | --- |
| `semver: major` | A breaking change |
| `semver: minor` | A new feature that doesn't break anything |
| `semver: patch` | A fix, docs, tooling, or any other change |

## How a release is made

1. When a pull request is merged and CI passes on `main`, the **Release** workflow updates one release draft.
2. The first release is `v0.1.0`. After that, it finds the highest stable release, looks at the version labels on every pull request merged since that release was published, and raises the version by the largest one. A pull request with no label counts as a patch. If a published pre-release is already ahead (for example `v0.3.0-rc.1`), the next version finishes it (`v0.3.0`).
3. The draft's notes are generated from those pull requests, grouped by label, with breaking changes first.
4. The maintainer reviews the draft, can change its version (for example to `v1.0.0`, or to a pre-release such as `v0.3.0-rc.1` with **Set as a pre-release** ticked), and presses **Publish release**. Publishing creates the tag.
5. The **Release check** workflow then checks the published tag. If it fails, edit the release's tag, or delete the release and publish it again.

The scripts behind this are in `.github/scripts/semver.py`, with tests in `.github/tests/test_semver.py`.
