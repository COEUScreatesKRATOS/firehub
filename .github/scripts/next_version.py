"""Work out FireHub's next release version.

Usage: python3 .github/scripts/next_version.py [LATEST_TAG]

LATEST_TAG is the tag of the newest published release, such as "v0.3.0", or
empty when nothing has been released yet. The script prints the next version:
v0.1.0 for the first release, and otherwise the latest version with its minor
number raised by one (v0.3.0 becomes v0.4.0, v1.2.5 becomes v1.3.0).

The maintainer can still change the version on the release draft before
publishing it, for example to make a patch release or a 1.0.
"""

import re
import sys

FIRST_VERSION = "v0.1.0"
SEMVER_TAG = re.compile(r"^v?(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)$")


def next_version(latest_tag: str) -> str:
    """Return the version after latest_tag, or the first version if it is empty."""
    latest_tag = latest_tag.strip()
    if not latest_tag:
        return FIRST_VERSION
    match = SEMVER_TAG.match(latest_tag)
    if match is None:
        raise ValueError(
            f"Latest release tag '{latest_tag}' is not a version like v1.2.3. "
            "Rename it, or publish a release with a tag like that."
        )
    major = int(match["major"])
    minor = int(match["minor"]) + 1
    return f"v{major}.{minor}.0"


def main(argv: list[str]) -> int:
    latest = argv[1] if len(argv) > 1 else ""
    try:
        print(next_version(latest))
    except ValueError as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
