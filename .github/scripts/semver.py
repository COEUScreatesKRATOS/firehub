"""Strict Semantic Versioning 2.0.0 for FireHub releases.

FireHub release tags are "v" followed by a version that follows SemVer 2.0.0
exactly (https://semver.org/spec/v2.0.0.html): MAJOR.MINOR.PATCH, an optional
pre-release ("-rc.1") and optional build metadata ("+build.5"). For example
v0.1.0, v1.4.2, v2.0.0-rc.1. See .github/RELEASING.md for the full rules.

Commands (used by the release workflows):

  next --releases FILE --pulls FILE
      Work out the next version from the published releases and the pull
      requests merged since the newest stable release. Prints key=value lines
      for $GITHUB_OUTPUT: version, previous, bump.

  check-release --tag TAG --prerelease true|false --releases FILE
      Check a release that was just published: its tag must be a strict
      version, match the release's pre-release setting, and be higher than
      every other published release.

  check-labels --labels JSON
      Check that a pull request has exactly one "semver: ..." label.

FILE arguments hold one JSON object per line, as printed by
`gh api --paginate ... --jq '.[] | {...}'`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from functools import total_ordering

# The regular expression from semver.org, with a required "v" in front.
TAG = re.compile(
    r"^v(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<prerelease>(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)"
    r"(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?"
    r"(?:\+(?P<build>[0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$"
)

# Pull request labels that say how a change affects the version.
LABELS = {"semver: major": "major", "semver: minor": "minor", "semver: patch": "patch"}
BUMP_ORDER = ["patch", "minor", "major"]
# A pull request with no "semver: ..." label counts as a patch.
DEFAULT_BUMP = "patch"


class VersionError(ValueError):
    """A tag or release that breaks the versioning rules."""


@total_ordering
@dataclass(frozen=True)
class Version:
    major: int
    minor: int
    patch: int
    prerelease: tuple[str, ...] = ()
    build: str = ""

    @classmethod
    def parse(cls, tag: str) -> Version:
        match = TAG.match(tag)
        if match is None:
            raise VersionError(
                f"'{tag}' is not a strict SemVer tag. Use 'v' and MAJOR.MINOR.PATCH, "
                "for example v1.2.3 or v2.0.0-rc.1."
            )
        prerelease = match["prerelease"]
        return cls(
            int(match["major"]),
            int(match["minor"]),
            int(match["patch"]),
            tuple(prerelease.split(".")) if prerelease else (),
            match["build"] or "",
        )

    def __str__(self) -> str:
        text = f"v{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            text += "-" + ".".join(self.prerelease)
        if self.build:
            text += "+" + self.build
        return text

    @property
    def is_prerelease(self) -> bool:
        return bool(self.prerelease)

    @property
    def core(self) -> Version:
        return Version(self.major, self.minor, self.patch)

    def _key(self):
        # SemVer 2.0.0 section 11: compare the numbers, then a version with a
        # pre-release sorts before the same version without one, then
        # pre-release fields compare one by one (numbers below text, numbers
        # by value, text in ASCII order, and more fields win a tie). Build
        # metadata does not count.
        def field(part: str):
            return (0, int(part), "") if part.isdigit() else (1, 0, part)

        pre = (1,) if not self.prerelease else (0, tuple(field(p) for p in self.prerelease))
        return (self.major, self.minor, self.patch, pre)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Version) and self._key() == other._key()

    def __lt__(self, other: Version) -> bool:
        return self._key() < other._key()

    def __hash__(self) -> int:
        return hash(self._key())

    def bump(self, level: str) -> Version:
        """Return the next stable version for a change of the given level.

        Before 1.0.0 (major version zero) anything may change, so a breaking
        change raises the minor number instead of reaching 1.0.0. Going to
        1.0.0 is a choice the maintainer makes by hand.
        """
        if level not in BUMP_ORDER:
            raise ValueError(f"Unknown bump level '{level}'")
        if level == "major" and self.major == 0:
            level = "minor"
        if level == "major":
            return Version(self.major + 1, 0, 0)
        if level == "minor":
            return Version(self.major, self.minor + 1, 0)
        return Version(self.major, self.minor, self.patch + 1)


# Where versions start, as the SemVer FAQ suggests for initial development.
FIRST_VERSION = Version(0, 1, 0)


def read_lines(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def published(releases: list[dict]) -> list[tuple[Version, dict]]:
    """Parse every published release's tag. Any tag that breaks the rules is an error."""
    parsed, bad = [], []
    for release in releases:
        if release.get("draft"):
            continue
        try:
            parsed.append((Version.parse(release["tag_name"]), release))
        except VersionError:
            bad.append(release["tag_name"])
    if bad:
        raise VersionError(
            "These published releases don't have strict SemVer tags: "
            + ", ".join(bad)
            + ". Fix or delete them before the next release."
        )
    return parsed


def label_bump(labels: list[str]) -> str | None:
    found = sorted({LABELS[name] for name in labels if name in LABELS}, key=BUMP_ORDER.index)
    return found[-1] if found else None


def next_version(releases: list[dict], pulls: list[dict]) -> dict[str, str]:
    """Work out the next version.

    The first release is v0.1.0, as the SemVer FAQ suggests for initial
    development. After that, the base is the highest stable release. The bump
    is the largest "semver: ..." label among pull requests merged into main
    since that release was published; unlabelled ones count as a patch. If a
    published pre-release is already ahead of the result (for example
    v0.3.0-rc.1 when the result is v0.2.1), the next version is that
    pre-release's final version.
    """
    versions = published(releases)
    stable = [(v, r) for v, r in versions if not v.is_prerelease and not r.get("prerelease")]
    if stable:
        base, base_release = max(stable, key=lambda item: item[0])
        since = base_release.get("published_at") or ""
    else:
        base, since = Version(0, 0, 0), ""

    merged = [p for p in pulls if p.get("merged_at") and p["merged_at"] > since]
    if not merged:
        return {"version": "", "previous": str(base) if stable else "", "bump": "none"}
    levels = [label_bump(p.get("labels") or []) or DEFAULT_BUMP for p in merged]
    bump = max(levels, key=BUMP_ORDER.index)

    candidate = base.bump(bump) if stable else FIRST_VERSION
    highest = max((v for v, _ in versions), default=None)
    if highest is not None and highest >= candidate:
        candidate = highest.core if highest.is_prerelease else highest.bump(bump)
    return {"version": str(candidate), "previous": str(base) if stable else "", "bump": bump}


def check_release(tag: str, prerelease: bool, releases: list[dict]) -> None:
    version = Version.parse(tag)
    if version.is_prerelease != prerelease:
        if version.is_prerelease:
            raise VersionError(
                f"{tag} is a pre-release version, so tick 'Set as a pre-release' on it."
            )
        raise VersionError(
            f"{tag} is marked as a pre-release but has no pre-release part (such as -rc.1)."
        )
    others = [v for v, r in published(r for r in releases if r.get("tag_name") != tag)]
    higher = [str(v) for v in others if v >= version]
    if higher:
        raise VersionError(
            f"{tag} must be higher than every earlier release, but these are the same or "
            "higher: " + ", ".join(sorted(higher))
        )


def check_labels(labels: list[str]) -> None:
    semver = [name for name in labels if name.lower().startswith("semver:")]
    unknown = [name for name in semver if name not in LABELS]
    if unknown:
        raise VersionError(f"Unknown version label: {', '.join(unknown)}")
    if len(semver) != 1:
        raise VersionError(
            "Add exactly one version label: 'semver: major' (breaking change), "
            "'semver: minor' (new feature) or 'semver: patch' (fix or other change). "
            f"This pull request has {len(semver)}."
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    nxt = commands.add_parser("next")
    nxt.add_argument("--releases", required=True)
    nxt.add_argument("--pulls", required=True)
    chk = commands.add_parser("check-release")
    chk.add_argument("--tag", required=True)
    chk.add_argument("--prerelease", required=True, choices=["true", "false"])
    chk.add_argument("--releases", required=True)
    lab = commands.add_parser("check-labels")
    lab.add_argument("--labels", required=True)
    args = parser.parse_args(argv)

    try:
        if args.command == "next":
            result = next_version(read_lines(args.releases), read_lines(args.pulls))
            for key, value in result.items():
                print(f"{key}={value}")
        elif args.command == "check-release":
            check_release(args.tag, args.prerelease == "true", read_lines(args.releases))
            print(f"{args.tag} follows the versioning rules.")
        else:
            check_labels(json.loads(args.labels))
            print("The version label is set.")
    except VersionError as error:
        print(f"::error::{error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
