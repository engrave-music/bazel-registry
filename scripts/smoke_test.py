#!/usr/bin/env python3
"""Run the registry smoke build locally or in CI.

Single source of truth for smoke-testing the latest non-yanked version of every
module in this registry. Locally, reuses a persistent `.smoke/` workspace and
shared engrave Bazel caches so repeated runs stay fast; in CI (`--ci`), uses an
isolated temporary directory.
"""

from __future__ import annotations

import argparse
import json
import ntpath
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SMOKE_FILES = ("BUILD.bazel", "smoke_consumer.cpp", "smoke_loia.cpp")
ALL_TARGETS = ("//:smoke_consumer", "//:smoke_loia")


def default_platform() -> str:
    if os.name == "nt":
        return "@xclang//platforms:x86_64-pc-windows-msvc"
    return "@xclang//platforms:x86_64-unknown-linux-gnu"


def sanitize_bazel_env() -> dict[str, str]:
    """Keep Windows Bazel startup options stable across sill and pwsh."""
    env = dict(os.environ)
    if os.name != "nt" or env.get("BAZEL_SH", "").strip():
        return env
    sill_tools = env.get("SILL_TOOLS_DIR", "").strip()
    if not sill_tools:
        return env
    path_key = next((k for k in env if k.upper() == "PATH"), None)
    if path_key is None or not env[path_key]:
        return env
    sill_root = ntpath.dirname(ntpath.normpath(sill_tools)).casefold()
    kept = [
        entry
        for entry in env[path_key].split(";")
        if entry and ntpath.normpath(entry).casefold() != sill_root
    ]
    env[path_key] = ";".join(kept)
    return env


def find_bazel(repo_root: Path, explicit: str | None) -> str:
    if explicit:
        return explicit
    for exe in ("bazelisk", "bazel"):
        found = shutil.which(exe)
        if found:
            return found
    sibling_pixi = repo_root.parent / "engrave-mcp" / ".pixi" / "envs" / "default"
    for rel in (
        "Library/bin/bazelisk.exe",
        "bin/bazelisk",
        "Library/bin/bazel.exe",
        "bin/bazel",
    ):
        cand = sibling_pixi / rel
        if cand.is_file():
            return str(cand)
    raise FileNotFoundError(
        "bazelisk/bazel not found on PATH or in sibling ../engrave-mcp/.pixi; pass --bazel"
    )


def resolve_local_cache(
    repo_root: Path, explicit: str | None, env_var: str, sibling_rel: str
) -> Path | None:
    if explicit:
        return Path(explicit).expanduser().resolve()
    from_env = os.environ.get(env_var, "").strip()
    if from_env:
        return Path(from_env).expanduser().resolve()
    sibling = repo_root.parent / "engrave-mcp" / sibling_rel
    if sibling.is_dir():
        return sibling.resolve()
    return None


def latest_non_yanked_versions(modules_dir: Path) -> dict[str, str]:
    latest: dict[str, str] = {}
    for mod_dir in sorted(p for p in modules_dir.iterdir() if p.is_dir()):
        meta = json.loads((mod_dir / "metadata.json").read_text(encoding="utf-8"))
        yanked = meta.get("yanked_versions", {})
        non_yanked = [v for v in meta["versions"] if v not in yanked]
        if not non_yanked:
            raise SystemExit(f"ERROR: no non-yanked versions for {mod_dir.name}")
        latest[mod_dir.name] = non_yanked[-1]
    return latest


def render_module_bazel(
    latest: dict[str, str], overrides: dict[str, Path]
) -> str:
    remaining = dict(latest)
    xclang_ver = remaining.pop("xclang")
    lines = [
        'module(name = "registry_smoke", version = "0.0.0")',
        "",
        'bazel_dep(name = "platforms", version = "1.0.0")',
        'bazel_dep(name = "rules_cc", version = "0.2.28")',
        f'bazel_dep(name = "xclang", version = "{xclang_ver}")',
        'xclang = use_extension("@xclang//bazel:extensions.bzl", "xclang")',
        "xclang.windows_sdk(accept_license = True)",
        "",
    ]
    for name, ver in sorted(remaining.items()):
        lines.append(f'bazel_dep(name = "{name}", version = "{ver}")')

    if overrides:
        lines.append("")
        for name, path in sorted(overrides.items()):
            lines.append("local_path_override(")
            lines.append(f'    module_name = "{name}",')
            lines.append(f'    path = "{path.as_posix()}",')
            lines.append(")")

    return "\n".join(lines) + "\n"


def write_if_changed(path: Path, data: bytes) -> None:
    if path.is_file() and path.read_bytes() == data:
        return
    path.write_bytes(data)


def parse_overrides(raw_overrides: list[str]) -> dict[str, Path]:
    overrides: dict[str, Path] = {}
    for item in raw_overrides:
        if "=" not in item:
            raise SystemExit(f"ERROR: invalid --override {item!r}, expected <module>=<path>")
        name, raw_path = item.split("=", 1)
        path = Path(raw_path).expanduser().resolve()
        if not path.is_dir():
            raise SystemExit(f"ERROR: --override path for {name!r} does not exist: {path}")
        overrides[name.strip()] = path
    return overrides


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--platform",
        default=default_platform(),
        help="Target Bazel platform (default: host platform, MSVC on Windows)",
    )
    parser.add_argument(
        "--cmd",
        choices=("run", "build"),
        default="run",
        help="Bazel subcommand to execute (default: run)",
    )
    parser.add_argument(
        "--target",
        action="append",
        dest="targets",
        help="Specific target(s) to build/run (e.g. //:smoke_loia). Default: all smoke targets.",
    )
    parser.add_argument(
        "--override",
        action="append",
        default=[],
        help="Apply local_path_override for testing unreleased checkouts, e.g. --override loia=E:/OSS/loia",
    )
    parser.add_argument(
        "--ci",
        action="store_true",
        help="CI mode: use an isolated temporary directory and do not auto-attach local caches",
    )
    parser.add_argument(
        "--workdir",
        help="Explicit smoke workspace directory (default: <repo>/.smoke locally, mktemp in --ci)",
    )
    parser.add_argument("--bazel", help="Explicit path to bazelisk/bazel binary")
    parser.add_argument("--repo-cache", help="Explicit --repository_cache path")
    parser.add_argument("--disk-cache", help="Explicit --disk_cache path")
    parser.add_argument(
        "--no-local-cache",
        action="store_true",
        help="Do not auto-discover local engrave-mcp Bazel caches",
    )
    parser.add_argument(
        "--skip-validate",
        action="store_true",
        help="Skip running scripts/validate_registry.py before smoke build",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent

    if not args.skip_validate:
        rc = subprocess.run(
            [sys.executable, str(repo_root / "scripts" / "validate_registry.py")],
            cwd=repo_root,
        ).returncode
        if rc != 0:
            return rc

    overrides = parse_overrides(args.override)
    latest = latest_non_yanked_versions(repo_root / "modules")
    module_bazel_text = render_module_bazel(latest, overrides)
    print(module_bazel_text, end="")

    bazel_bin = find_bazel(repo_root, args.bazel)
    env = sanitize_bazel_env()
    targets = args.targets if args.targets else list(ALL_TARGETS)
    targets = [t if t.startswith("//") else f"//:{t}" for t in targets]

    tmp_dir: Path | None = None
    if args.workdir:
        workdir = Path(args.workdir).expanduser().resolve()
        workdir.mkdir(parents=True, exist_ok=True)
    elif args.ci:
        tmp_dir = Path(tempfile.mkdtemp(prefix="bazel-registry-smoke-"))
        workdir = tmp_dir
    else:
        workdir = repo_root / ".smoke"
        workdir.mkdir(parents=True, exist_ok=True)

    try:
        write_if_changed(
            workdir / ".bazelversion", (repo_root / ".bazelversion").read_bytes()
        )
        write_if_changed(
            workdir / "MODULE.bazel", module_bazel_text.encode("utf-8")
        )
        smoke_src = repo_root / "smoke"
        for fname in SMOKE_FILES:
            write_if_changed(workdir / fname, (smoke_src / fname).read_bytes())

        common_flags = [
            f"--registry={repo_root.as_uri()}",
            "--registry=https://bcr.bazel.build/",
            "--repo_env=BAZEL_DO_NOT_DETECT_CPP_TOOLCHAIN=1",
            "--cxxopt=-std=c++23",
            "--@harfbuzz//:freetype=@freetype",
            f"--platforms={args.platform}",
        ]

        if not args.ci and not args.no_local_cache:
            repo_cache = resolve_local_cache(
                repo_root,
                args.repo_cache,
                "ENGRAVE_BAZEL_REPO_CACHE",
                "build/.bazel_repo_cache",
            )
            disk_cache = resolve_local_cache(
                repo_root,
                args.disk_cache,
                "ENGRAVE_BAZEL_DISK_CACHE",
                "build/.bazel_disk_cache",
            )
            if repo_cache is not None:
                repo_cache.mkdir(parents=True, exist_ok=True)
                common_flags.append(f"--repository_cache={repo_cache.as_posix()}")
                common_flags.append("--repo_contents_cache=")
            if disk_cache is not None:
                disk_cache.mkdir(parents=True, exist_ok=True)
                common_flags.append(f"--disk_cache={disk_cache.as_posix()}")
        else:
            if args.repo_cache:
                common_flags.append(
                    f"--repository_cache={Path(args.repo_cache).expanduser().resolve().as_posix()}"
                )
            if args.disk_cache:
                common_flags.append(
                    f"--disk_cache={Path(args.disk_cache).expanduser().resolve().as_posix()}"
                )

        if args.cmd == "run":
            for target in targets:
                cmd = [bazel_bin, "run", *common_flags, target]
                print(f"+ {' '.join(cmd)}", flush=True)
                rc = subprocess.run(cmd, cwd=workdir, env=env).returncode
                if rc != 0:
                    return rc
        else:
            cmd = [bazel_bin, "build", *common_flags, *targets]
            print(f"+ {' '.join(cmd)}", flush=True)
            rc = subprocess.run(cmd, cwd=workdir, env=env).returncode
            if rc != 0:
                return rc
        return 0
    finally:
        if tmp_dir is not None:
            subprocess.run(
                [bazel_bin, "shutdown"],
                cwd=workdir,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
