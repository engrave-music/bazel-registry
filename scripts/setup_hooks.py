#!/usr/bin/env python3
"""Install the git hooks in hooks/ into this clone's hooks directory.

Usage:
    python scripts/setup_hooks.py
"""

import os
import shutil
import subprocess
import sys


def main() -> int:
    repo_root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()
    src_dir = os.path.join(repo_root, "hooks")
    dst_dir = subprocess.check_output(
        ["git", "rev-parse", "--path-format=absolute", "--git-path", "hooks"], cwd=repo_root, text=True
    ).strip()

    if not os.path.isdir(src_dir):
        print(f"error: {src_dir} not found", file=sys.stderr)
        return 1

    hooks = sorted(f for f in os.listdir(src_dir) if not f.startswith("."))
    os.makedirs(dst_dir, exist_ok=True)
    for name in hooks:
        src = os.path.join(src_dir, name)
        dst = os.path.join(dst_dir, name)
        if os.path.lexists(dst):
            os.remove(dst)
        rel = os.path.relpath(src, dst_dir)
        try:
            os.symlink(rel, dst)
            print(f"  {name} -> {rel} (symlink)")
        except OSError:
            shutil.copy2(src, dst)
            os.chmod(dst, 0o755)
            print(f"  {name} -> {dst} (copied; rerun after editing hooks/{name})")

    print(f"Installed {len(hooks)} hook(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
