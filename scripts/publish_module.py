#!/usr/bin/env python3
"""Publish a tagged module release into this Bazel registry and verify it.

Examples:
    python scripts/publish_module.py loia 0.19.2
    python scripts/publish_module.py loia 0.19.2 --from-checkout E:/OSS/loia
    python scripts/publish_module.py loia 0.19.2 --skip-smoke

After committing and pushing, wait for GitHub Actions with
`python scripts/check_ci.py --wait`.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import urllib.request
from io import BytesIO
from pathlib import Path


def sri_sha256_bytes(data: bytes) -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(data).digest()).decode("ascii")


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def infer_template(
    mod_dir: Path, prev_ver: str, new_ver: str, tag_override: str | None
) -> tuple[str, str]:
    prev_src = json.loads((mod_dir / prev_ver / "source.json").read_text(encoding="utf-8"))
    prev_url = prev_src["url"]
    prev_prefix = prev_src.get("strip_prefix", "")

    if tag_override:
        url = re.sub(r"/tags/[^/]+\.tar\.gz$", f"/tags/{tag_override}.tar.gz", prev_url)
    else:
        url = prev_url.replace(prev_ver, new_ver)

    strip_prefix = prev_prefix.replace(prev_ver, new_ver)
    return url, strip_prefix


def extract_module_bazel_from_tarball(data: bytes, strip_prefix: str) -> str:
    target = f"{strip_prefix.rstrip('/')}/MODULE.bazel" if strip_prefix else "MODULE.bazel"
    with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as tf:
        for member in tf.getmembers():
            norm = member.name.lstrip("./")
            if norm == target:
                f = tf.extractfile(member)
                if f is None:
                    raise SystemExit(f"ERROR: {target} in tarball is not a regular file")
                return f.read().decode("utf-8").replace("\r\n", "\n")
    raise SystemExit(f"ERROR: {target!r} not found in archive")


def update_readme_version(readme_path: Path, module: str, version: str) -> bool:
    if not readme_path.is_file():
        return False
    text = readme_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    pattern = re.compile(rf"^(\|\s*`{re.escape(module)}`\s*\|\s*`)([^`]+)(`\s*\|)", re.M)
    new_text, count = pattern.subn(rf"\g<1>{version}\g<3>", text, count=1)
    if count and new_text != text:
        write_lf(readme_path, new_text)
        return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", help="Module name under modules/ (e.g. loia)")
    parser.add_argument("version", help="New module version (e.g. 0.19.2)")
    parser.add_argument("--url", help="Explicit archive URL (default: inferred from previous version)")
    parser.add_argument("--tag", help="Explicit git tag name for GitHub refs/tags/<tag>.tar.gz")
    parser.add_argument(
        "--strip-prefix",
        help="Explicit strip_prefix (default: inferred from previous version)",
    )
    parser.add_argument(
        "--from-checkout",
        help="Optional local module checkout to cross-check MODULE.bazel against the downloaded tarball",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing modules/<module>/<version>/ directory",
    )
    parser.add_argument(
        "--skip-smoke",
        action="store_true",
        help="Skip running scripts/smoke_test.py after schema validation",
    )
    parser.add_argument(
        "--smoke-target",
        action="append",
        dest="smoke_targets",
        help="Limit smoke_test.py to specific target(s) (e.g. //:smoke_loia)",
    )
    parser.add_argument(
        "--platform",
        help="Forward --platform to scripts/smoke_test.py",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    mod_dir = repo_root / "modules" / args.module
    meta_path = mod_dir / "metadata.json"
    if not meta_path.is_file():
        raise SystemExit(f"ERROR: module {args.module!r} not found at {meta_path}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    versions: list[str] = list(meta["versions"])
    if not versions:
        raise SystemExit(f"ERROR: {meta_path} has no existing versions to infer from")

    ver_dir = mod_dir / args.version
    if ver_dir.exists() and not args.force:
        raise SystemExit(
            f"ERROR: {ver_dir} already exists (pass --force to overwrite)"
        )

    inferred_url, inferred_prefix = infer_template(
        mod_dir, versions[-1], args.version, args.tag
    )
    url = args.url or inferred_url
    strip_prefix = args.strip_prefix if args.strip_prefix is not None else inferred_prefix

    print(f"Downloading {url} ...", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "engrave-bazel-registry/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        tarball_bytes = resp.read()

    integrity = sri_sha256_bytes(tarball_bytes)
    print(f"SRI integrity: {integrity} ({len(tarball_bytes)} bytes)")

    module_bazel = extract_module_bazel_from_tarball(tarball_bytes, strip_prefix)
    if args.from_checkout:
        checkout_mod = (
            Path(args.from_checkout).expanduser().resolve() / "MODULE.bazel"
        )
        if not checkout_mod.is_file():
            raise SystemExit(f"ERROR: {checkout_mod} not found")
        checkout_text = checkout_mod.read_text(encoding="utf-8").replace("\r\n", "\n")
        if checkout_text != module_bazel:
            raise SystemExit(
                f"ERROR: tarball MODULE.bazel differs from {checkout_mod}; "
                "did you push the tag from the latest commit?"
            )

    source_obj: dict[str, str] = {
        "integrity": integrity,
        "url": url,
    }
    if strip_prefix:
        source_obj["strip_prefix"] = strip_prefix

    write_lf(ver_dir / "MODULE.bazel", module_bazel)
    write_lf(ver_dir / "source.json", json.dumps(source_obj, indent=2) + "\n")

    if args.version not in versions:
        versions.append(args.version)
        meta["versions"] = versions
        write_lf(meta_path, json.dumps(meta, indent=2) + "\n")

    if update_readme_version(repo_root / "README.md", args.module, args.version):
        print(f"Updated README.md for {args.module} -> {args.version}")

    rc = subprocess.run(
        [sys.executable, str(repo_root / "scripts" / "validate_registry.py")],
        cwd=repo_root,
    ).returncode
    if rc != 0:
        return rc

    if not args.skip_smoke:
        smoke_cmd = [
            sys.executable,
            str(repo_root / "scripts" / "smoke_test.py"),
            "--skip-validate",
        ]
        if args.platform:
            smoke_cmd += ["--platform", args.platform]
        for t in args.smoke_targets or []:
            smoke_cmd += ["--target", t]
        rc = subprocess.run(smoke_cmd, cwd=repo_root).returncode
        if rc != 0:
            return rc

    if args.skip_smoke or args.smoke_targets:
        skipped = "--skip-smoke" if args.skip_smoke else "--smoke-target"
        print(
            f"WARNING: {skipped} was used, so not every smoke target was built. "
            "Run the full `python scripts/smoke_test.py` before pushing; CI builds all targets.",
            file=sys.stderr,
        )

    print(f"Ready to commit {args.module}@{args.version} in {repo_root}")
    print("After pushing, verify CI with: python scripts/check_ci.py --wait")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
