#!/usr/bin/env python3
"""Validate BCR schema, metadata, MODULE.bazel headers, overlay SRI hashes, and smoke wiring."""

from __future__ import annotations

import ast
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

SRI_RE = re.compile(r"^sha256-[A-Za-z0-9+/]{43}=$")
MODULE_HEADER_RE = re.compile(
    r'module\s*\((.*?)\)',
    re.DOTALL,
)
NAME_RE = re.compile(r'name\s*=\s*"([^"]+)"')
VERSION_RE = re.compile(r'version\s*=\s*"([^"]+)"')
TARGET_NAME_RE = re.compile(r'^\s*name\s*=\s*"([^"]+)"', re.M)
EXTERNAL_REPO_RE = re.compile(r'"@([A-Za-z0-9_.\-]+)//')
# Modules resolved from BCR rather than this registry.
STANDARD_MODULES = frozenset({"bazel_skylib", "bazel_tools", "platforms", "rules_cc"})


def sri_sha256(path: Path) -> str:
    digest = hashlib.sha256(path.read_bytes()).digest()
    return "sha256-" + base64.b64encode(digest).decode("ascii")


def check_sri(value: object, label: str, errors: list[str]) -> None:
    if not isinstance(value, str) or not SRI_RE.match(value):
        errors.append(f"{label}: invalid sha256 SRI string {value!r}")


def check_lf(path: Path, rel_label: str, errors: list[str]) -> None:
    if b"\r\n" in path.read_bytes():
        errors.append(f"{rel_label}: contains CRLF line endings (expected LF)")


def validate_registry(root: Path) -> list[str]:
    errors: list[str] = []

    reg_json = root / "bazel_registry.json"
    if not reg_json.is_file():
        errors.append("missing bazel_registry.json")
    else:
        check_lf(reg_json, "bazel_registry.json", errors)
        try:
            data = json.loads(reg_json.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                errors.append("bazel_registry.json must be a JSON object")
        except json.JSONDecodeError as exc:
            errors.append(f"bazel_registry.json invalid JSON: {exc}")

    modules_dir = root / "modules"
    if not modules_dir.is_dir():
        errors.append("missing modules/ directory")
        return errors

    module_dirs = sorted(p for p in modules_dir.iterdir() if p.is_dir())
    if not module_dirs:
        errors.append("no modules found under modules/")
        return errors

    for mod_dir in module_dirs:
        mod_name = mod_dir.name
        meta_path = mod_dir / "metadata.json"
        if not meta_path.is_file():
            errors.append(f"{mod_name}: missing metadata.json")
            continue

        check_lf(meta_path, f"{mod_name}/metadata.json", errors)
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{mod_name}/metadata.json invalid JSON: {exc}")
            continue

        for key in ("homepage", "maintainers", "repository", "versions", "yanked_versions"):
            if key not in meta:
                errors.append(f"{mod_name}/metadata.json missing key {key!r}")

        versions = meta.get("versions")
        if not isinstance(versions, list) or not versions:
            errors.append(f"{mod_name}/metadata.json versions must be a non-empty list")
            continue

        dir_versions = sorted(p.name for p in mod_dir.iterdir() if p.is_dir())
        if sorted(versions) != dir_versions:
            errors.append(
                f"{mod_name}/metadata.json versions {versions!r} != directories {dir_versions!r}"
            )

        yanked = meta.get("yanked_versions")
        if not isinstance(yanked, dict):
            errors.append(f"{mod_name}/metadata.json yanked_versions must be a JSON object")
        else:
            for yver, reason in yanked.items():
                if yver not in versions:
                    errors.append(
                        f"{mod_name}/metadata.json yanked_versions key {yver!r} not in versions {versions!r}"
                    )
                if not isinstance(reason, str) or not reason.strip():
                    errors.append(
                        f"{mod_name}/metadata.json yanked_versions[{yver!r}] must be a non-empty string"
                    )

        for ver in dir_versions:
            ver_dir = mod_dir / ver
            mod_bazel = ver_dir / "MODULE.bazel"
            src_json = ver_dir / "source.json"

            if not mod_bazel.is_file():
                errors.append(f"{mod_name}/{ver}: missing MODULE.bazel")
            else:
                check_lf(mod_bazel, f"{mod_name}/{ver}/MODULE.bazel", errors)
                text = mod_bazel.read_text(encoding="utf-8")
                hdr_match = MODULE_HEADER_RE.search(text)
                if not hdr_match:
                    errors.append(f"{mod_name}/{ver}/MODULE.bazel missing module(...) block")
                else:
                    hdr = hdr_match.group(1)
                    nm = NAME_RE.search(hdr)
                    vm = VERSION_RE.search(hdr)
                    if not nm or nm.group(1) != mod_name:
                        errors.append(
                            f"{mod_name}/{ver}/MODULE.bazel name mismatch: {nm.group(1) if nm else None!r}"
                        )
                    if not vm or vm.group(1) != ver:
                        errors.append(
                            f"{mod_name}/{ver}/MODULE.bazel version mismatch: {vm.group(1) if vm else None!r}"
                        )

            if not src_json.is_file():
                errors.append(f"{mod_name}/{ver}: missing source.json")
                continue

            check_lf(src_json, f"{mod_name}/{ver}/source.json", errors)
            try:
                src = json.loads(src_json.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"{mod_name}/{ver}/source.json invalid JSON: {exc}")
                continue

            url = src.get("url")
            if not isinstance(url, str) or not url.startswith("https://"):
                errors.append(f"{mod_name}/{ver}/source.json invalid url {url!r}")
            check_sri(src.get("integrity"), f"{mod_name}/{ver}/source.json integrity", errors)

            overlay_dir = ver_dir / "overlay"
            overlay_map = src.get("overlay")
            if overlay_dir.is_dir():
                overlay_files = sorted(p for p in overlay_dir.rglob("*") if p.is_file())
                for p in overlay_files:
                    check_lf(p, f"{mod_name}/{ver}/overlay/{p.relative_to(overlay_dir).as_posix()}", errors)
                actual_files = {
                    p.relative_to(overlay_dir).as_posix(): sri_sha256(p)
                    for p in overlay_files
                }
                if not isinstance(overlay_map, dict):
                    errors.append(
                        f"{mod_name}/{ver}/source.json missing 'overlay' object for overlay/ files"
                    )
                    continue
                if set(overlay_map.keys()) != set(actual_files.keys()):
                    errors.append(
                        f"{mod_name}/{ver}/source.json overlay keys {sorted(overlay_map.keys())} "
                        f"!= overlay/ files {sorted(actual_files.keys())}"
                    )
                for rel, expected_sri in actual_files.items():
                    got_sri = overlay_map.get(rel)
                    if got_sri != expected_sri:
                        errors.append(
                            f"{mod_name}/{ver}/source.json overlay[{rel!r}]={got_sri!r} "
                            f"!= actual {expected_sri!r}"
                        )
            elif overlay_map is not None:
                errors.append(
                    f"{mod_name}/{ver}/source.json defines overlay without overlay/ directory"
                )

    errors.extend(validate_smoke(root))
    return errors


def smoke_test_constants(path: Path) -> dict[str, tuple[str, ...]]:
    """Read SMOKE_FILES and ALL_TARGETS from scripts/smoke_test.py without importing it."""
    found: dict[str, tuple[str, ...]] = {}
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in ("SMOKE_FILES", "ALL_TARGETS"):
                found[target.id] = tuple(ast.literal_eval(node.value))
    return found


def non_yanked_modules(modules_dir: Path) -> set[str]:
    names: set[str] = set()
    for mod_dir in modules_dir.iterdir():
        meta_path = mod_dir / "metadata.json"
        if not meta_path.is_file():
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        yanked = meta.get("yanked_versions") or {}
        if any(v not in yanked for v in meta.get("versions") or []):
            names.add(mod_dir.name)
    return names


def validate_smoke(root: Path) -> list[str]:
    errors: list[str] = []
    smoke_dir = root / "smoke"
    smoke_py = root / "scripts" / "smoke_test.py"
    build = smoke_dir / "BUILD.bazel"
    if not smoke_py.is_file() or not build.is_file():
        return [f"missing {smoke_py.relative_to(root)} or {build.relative_to(root)}"]

    consts = smoke_test_constants(smoke_py)
    for key in ("SMOKE_FILES", "ALL_TARGETS"):
        if key not in consts:
            errors.append(f"scripts/smoke_test.py: missing literal {key} tuple")
    if errors:
        return errors

    listed = set(consts["SMOKE_FILES"])
    on_disk = {p.name for p in smoke_dir.iterdir() if p.is_file() and p.suffix != ".md"}
    for name in sorted(listed - on_disk):
        errors.append(f"scripts/smoke_test.py SMOKE_FILES lists smoke/{name}, which does not exist")
    for name in sorted(on_disk - listed):
        errors.append(f"smoke/{name} is not listed in scripts/smoke_test.py SMOKE_FILES")

    build_text = build.read_text(encoding="utf-8")
    declared = set(TARGET_NAME_RE.findall(build_text))
    for label in consts["ALL_TARGETS"]:
        if not label.startswith("//:") or label[3:] not in declared:
            errors.append(f"scripts/smoke_test.py ALL_TARGETS {label!r} is not declared in smoke/BUILD.bazel")
    for name in sorted(declared - {label[3:] for label in consts["ALL_TARGETS"]}):
        errors.append(f"smoke/BUILD.bazel target {name!r} is missing from scripts/smoke_test.py ALL_TARGETS")

    available = non_yanked_modules(root / "modules")
    for repo in sorted(set(EXTERNAL_REPO_RE.findall(build_text)) - STANDARD_MODULES):
        if repo not in available:
            errors.append(
                f"smoke/BUILD.bazel references @{repo}, which has no non-yanked version under modules/"
            )
    return errors


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    errors = validate_registry(root)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    modules = sorted(p.name for p in (root / "modules").iterdir() if p.is_dir())
    print(f"OK: validated {len(modules)} modules ({', '.join(modules)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
