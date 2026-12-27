"""Report whether upstream has commits this checkout lacks. Never merges.

Local commits live on top of upstream, so ``merge --ff-only`` would fail.
Merging is done by hand with ``git rebase upstream/main``.

``main`` tracks the user's fork so GitHub Desktop pushes there, so this
compares against the ``upstream`` remote (IceHe's repository) by name.

Prints ``PROGRAM_AVAILABLE`` or ``PROGRAM_CURRENT``.
"""

import subprocess
import sys

from wuwa_score.git_support import ROOT, find_git, git_environment


def check_checkout(root, git, env, remote="upstream", branch="main"):
    command = [str(git), "-C", str(root)]
    subprocess.run([*command, "fetch", "--quiet", remote, branch], env=env, check=True, timeout=60)
    missing = subprocess.check_output([*command, "rev-list", "--count", f"HEAD..{remote}/{branch}"],
                                      env=env, text=True).strip()
    return int(missing) > 0


def main():
    git = find_git()
    if git is None:
        raise RuntimeError("未找到 Git。")
    print("PROGRAM_AVAILABLE" if check_checkout(ROOT, git, git_environment(git)) else "PROGRAM_CURRENT")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
