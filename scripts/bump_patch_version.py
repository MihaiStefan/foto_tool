from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TAG_RE = re.compile(r"^v(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)$")
VERSION_RE = re.compile(r'(?m)^(version\s*=\s*)"(?P<version>\d+\.\d+\.\d+)"\s*$')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bump pyproject.toml patch version after a vX.Y.Z release tag."
    )
    parser.add_argument("--tag", required=True, help="Release tag, for example v0.1.0.")
    parser.add_argument(
        "--project-file",
        type=Path,
        default=Path("pyproject.toml"),
        help="Path to pyproject.toml.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print the next version without writing.",
    )
    args = parser.parse_args(argv)

    tag_version = _version_from_tag(args.tag)
    project_text = args.project_file.read_text(encoding="utf-8")
    current_version = _version_from_pyproject(project_text)

    if current_version != tag_version:
        print(
            (
                f"Tag {args.tag} points to version {tag_version}, but "
                f"{args.project_file} contains {current_version}."
            ),
            file=sys.stderr,
        )
        return 1

    next_version = _next_patch_version(current_version)
    if not args.dry_run:
        args.project_file.write_text(
            VERSION_RE.sub(rf'\g<1>"{next_version}"', project_text, count=1),
            encoding="utf-8",
        )

    print(next_version)
    return 0


def _version_from_tag(tag: str) -> str:
    match = TAG_RE.fullmatch(tag)
    if match is None:
        raise SystemExit(f"Tag must match vX.Y.Z, got: {tag}")
    return ".".join((match["major"], match["minor"], match["patch"]))


def _version_from_pyproject(text: str) -> str:
    match = VERSION_RE.search(text)
    if match is None:
        raise SystemExit("Could not find project version in pyproject.toml")
    return match["version"]


def _next_patch_version(version_text: str) -> str:
    major, minor, patch = (int(part) for part in version_text.split("."))
    return f"{major}.{minor}.{patch + 1}"


if __name__ == "__main__":
    raise SystemExit(main())
