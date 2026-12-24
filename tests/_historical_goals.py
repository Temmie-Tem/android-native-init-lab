"""Read immutable goal and contract snapshots for closed-run assertions, even offline."""

import hashlib
from pathlib import Path
import subprocess


# Git blob IDs, independent of the current branch and working tree.
TOPIC34 = "7eaa49f31f829504cfa08450a0fc1ea10d4503ca"  # 2d6b638219:GOAL.md
D1_STOP = "92a1cca1831975ec1955e71051ae6177bd1da296"  # 9718b00d2a:GOAL.md
P319 = "6e02e19d6bbf078286410314388301aa1b608872"  # 0c9e794108:GOAL.md
PREF1 = "a0fd7019bd3a2d3536203e16db0825ab4dfca256"  # ea60a28fa2:GOAL.md
H35 = "0206d346fa0d382ee61b1aa70a41b4ff7b21fba6"  # deadfb884c:GOAL_A90.md


def historical_goal(blob: str) -> str:
    return _read_blob(blob)


def p319_target() -> str:
    # 0c9e794108:docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md
    return _read_blob("f84cd719f072aeb506b6f442ce3208d784e35037")


def _read_blob(blob: str) -> str:
    return subprocess.check_output(
        ["git", "--no-lazy-fetch", "--no-replace-objects", "cat-file", "blob", blob],
        cwd=Path(__file__).resolve().parents[1],
        timeout=10,
    ).decode("utf-8")


def closed_resident_target() -> str:
    """Authenticate the original P329–P344 clauses before testing the spent leases."""
    path = Path(__file__).resolve().parents[1] / "docs/archive/contracts/S22PLUS_RESIDENT_2026-12-18.md"
    _, start, rest = path.read_bytes().partition(b"````markdown\n")
    excerpt, end, _ = rest.partition(b"````\n")
    if not start or not end or hashlib.sha256(excerpt).hexdigest() != (
        "88de2679d0ea35cb8717a2a55d77150655064c146c157b8085b9c477428cd13e"
    ):
        raise ValueError("closed resident contract excerpt differs")
    return " ".join(excerpt.decode("utf-8").split())
