"""Read immutable goal and contract snapshots for closed-run assertions, even offline."""

from pathlib import Path
import subprocess


# Git blob IDs, independent of the current branch and working tree.
TOPIC34 = "7eaa49f31f829504cfa08450a0fc1ea10d4503ca"  # 2d6b638219:GOAL.md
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
