"""Check that non-merge commits in a git range follow Conventional Commits.

Usage: python3 scripts/check_commits.py <base>..<head>
"""

import re
import subprocess
import sys

TYPES = (
    "build",
    "chore",
    "ci",
    "docs",
    "feat",
    "fix",
    "perf",
    "refactor",
    "revert",
    "style",
    "test",
)
PATTERN = re.compile(rf"^(?:{'|'.join(TYPES)})(?:\([\w./-]+\))?!?: \S")


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    log = subprocess.run(
        ["git", "log", "--no-merges", "--format=%h %s", argv[1]],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    commits = [line.partition(" ") for line in log.splitlines()]
    bad = [(sha, subject) for sha, _, subject in commits if not PATTERN.match(subject)]
    for sha, subject in bad:
        print(f"not a conventional commit: {sha} {subject}")
    print(f"checked {len(commits)} commit(s), {len(bad)} invalid")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
