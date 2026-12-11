#!/usr/bin/env python3
"""Check (or wait on) the GitHub Actions CI run for a registry commit on main.

Examples:
    python scripts/check_ci.py                    # latest main run, no waiting
    python scripts/check_ci.py --wait             # wait on the run for local HEAD
    python scripts/check_ci.py --commit 7c023c3 --wait

Exits 0 only if the run concluded with success; otherwise prints the failed
jobs and an excerpt of their logs and exits 1. Requires an authenticated `gh`.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = "engrave-music/bazel-registry"
WORKFLOW = "CI"
BRANCH = "main"
ERROR_LINE_RE = re.compile(r"ERROR:|error:|##\[error\]")


def gh_json(*args: str) -> object:
    out = subprocess.check_output(["gh", *args], text=True, encoding="utf-8")
    return json.loads(out)


def list_runs(repo: str) -> list[dict]:
    runs = gh_json(
        "run", "list", "-R", repo, "--workflow", WORKFLOW, "--branch", BRANCH,
        "--event", "push", "-L", "30",
        "--json", "databaseId,headSha,status,conclusion,url,displayTitle,createdAt",
    )
    assert isinstance(runs, list)
    return runs


def find_run(repo: str, commit: str | None) -> dict | None:
    for run in list_runs(repo):
        if commit is None or run["headSha"].startswith(commit):
            return run
    return None


def resolve_commit(spec: str) -> str:
    repo_root = Path(__file__).resolve().parent.parent
    return subprocess.check_output(
        ["git", "rev-parse", f"{spec}^{{commit}}"], cwd=repo_root, text=True
    ).strip()


def report_failure(repo: str, run_id: int) -> None:
    view = gh_json("run", "view", str(run_id), "-R", repo, "--json", "jobs")
    assert isinstance(view, dict)
    for job in view.get("jobs", []):
        print(f"  {job['conclusion'] or job['status']:>10}  {job['name']}")
    log = subprocess.run(
        ["gh", "run", "view", str(run_id), "-R", repo, "--log-failed"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.splitlines()
    interesting = [line for line in log if ERROR_LINE_RE.search(line)]
    excerpt = (interesting or log)[-40:]
    if excerpt:
        print("--- failed log excerpt ---")
        print("\n".join(excerpt))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=REPO, help=f"GitHub repository (default: {REPO})")
    parser.add_argument(
        "--commit",
        help="Commit (sha or git rev) whose run to check (default: local HEAD with --wait, else latest run)",
    )
    parser.add_argument("--wait", action="store_true", help="Wait for the run to be created and to finish")
    parser.add_argument(
        "--appear-timeout", type=int, default=180,
        help="Seconds to wait for the run to appear after a push (default: 180)",
    )
    args = parser.parse_args()

    commit = args.commit
    if commit is None and args.wait:
        commit = "HEAD"
    if commit is not None and not all(c in "0123456789abcdef" for c in commit.lower()):
        commit = resolve_commit(commit)

    deadline = time.monotonic() + (args.appear_timeout if args.wait else 0)
    run = find_run(args.repo, commit)
    while run is None and time.monotonic() < deadline:
        time.sleep(10)
        run = find_run(args.repo, commit)
    if run is None:
        print(f"ERROR: no {WORKFLOW} run on {BRANCH} for commit {commit or '<any>'} in {args.repo}", file=sys.stderr)
        return 1

    run_id = run["databaseId"]
    print(f"{run['displayTitle']} ({run['headSha'][:10]}): {run['url']}", flush=True)

    if run["status"] != "completed":
        if not args.wait:
            print(f"status: {run['status']} (pass --wait to block until it finishes)")
            return 1
        subprocess.run(
            ["gh", "run", "watch", str(run_id), "-R", args.repo, "--interval", "30"],
            stdout=subprocess.DEVNULL,
        )
        run = gh_json("run", "view", str(run_id), "-R", args.repo, "--json", "status,conclusion,url")
        assert isinstance(run, dict)

    conclusion = run.get("conclusion")
    if conclusion == "success":
        print("CI: success")
        return 0
    print(f"CI: {conclusion or run.get('status')}", file=sys.stderr)
    report_failure(args.repo, run_id)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
