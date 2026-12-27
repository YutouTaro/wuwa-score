"""Report whether upstream has commits this checkout lacks. Never merges.

Local commits live on top of upstream, so ``merge --ff-only`` would fail.
Merging is done by hand with ``git rebase upstream/main``.

Prints ``PROGRAM_AVAILABLE`` or ``PROGRAM_CURRENT``.
"""

import subprocess
import sys

from wuwa_score.git_support import ROOT, find_git, git_environment


def check_checkout(root, git, env):
    command = [str(git), "-C", str(root)]
    subprocess.check_output([*command, "rev-parse", "--verify", "@{upstream}"], env=env)
    # Plain fetch uses the tracked remote, which is IceHe's upstream.
    subprocess.run([*command, "fetch", "--quiet"], env=env, check=True, timeout=60)
    missing = subprocess.check_output([*command, "rev-list", "--count", "HEAD..@{upstream}"],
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
