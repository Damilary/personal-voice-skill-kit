#!/usr/bin/env python3
"""Repository hygiene, attribution, packaging, and generic privacy scanner."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tomllib
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", "build", "dist"}
TEXT_SUFFIXES = {
    ".py", ".md", ".txt", ".json", ".toml", ".yml", ".yaml", ".template",
    ".cfg", ".ini", ".sh",
}
NO_SUFFIX_TEXT = {"LICENSE", "NOTICE", ".gitignore", ".gitattributes"}
FORBIDDEN_SUFFIXES = {
    ".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".sqlite", ".db",
    ".pyc", ".pyo", ".whl", ".zip", ".tar", ".gz",
}
MARKDOWN_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF\u2300-\u23FF\u2600-\u27BF\u2B50]")

GENERIC_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("INTERNATIONAL_PHONE", re.compile(r"(?<!\w)\+\d{1,3}(?:[ .()-]?\d){7,14}(?!\w)")),
    ("NIGERIAN_LOCAL_PHONE", re.compile(r"(?<!\d)0\d{10}(?!\d)")),
    (
        "WEBMAIL_ADDRESS",
        re.compile(
            r"[A-Za-z0-9._%+-]+@(?:gmail\.com|yahoo\.com|outlook\.com|hotmail\.com|"
            r"icloud\.com|proton\.me|protonmail\.com)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "API_KEY",
        re.compile(
            r"(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
            r"AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|xox[abprs]-[A-Za-z0-9-]{10,})"
        ),
    ),
    ("LOCAL_WINDOWS_HOME_PATH", re.compile(r"[A-Za-z]:\\Users\\[^\\\s]+(?:\\[^\s]*)?", re.IGNORECASE)),
    ("LOCAL_POSIX_HOME_PATH", re.compile(r"(?:/Users/|/home/)[A-Za-z0-9._-]+(?:/[^\s:]*)?", re.IGNORECASE)),
    ("PRIVATE_KEY_HEADER", re.compile(r"BEGIN\s+(?:RSA|OPENSSH|EC|PGP)\s+PRIVATE\s+KEY")),
)


def _skip_directory_name(name: str) -> bool:
    return (
        name in SKIP_DIRS
        or name.startswith(".venv")
        or name.endswith(".egg-info")
    )


def _walk_files(root: Path, errors: list[str]) -> list[Path]:
    found: list[Path] = []
    for current, directory_names, file_names in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        retained_directories: list[str] = []
        for directory_name in directory_names:
            candidate = current_path / directory_name
            if _skip_directory_name(directory_name):
                continue
            if candidate.is_symlink():
                relative = candidate.relative_to(root).as_posix()
                errors.append(f"{relative}: directory symlink is not allowed")
                continue
            retained_directories.append(directory_name)
        directory_names[:] = retained_directories

        for file_name in file_names:
            candidate = current_path / file_name
            if candidate.is_symlink():
                relative = candidate.relative_to(root).as_posix()
                errors.append(f"{relative}: file symlink is not allowed")
                continue
            found.append(candidate)
    return sorted(found)


def _load_denylist(denylist_path: Path | None) -> list[re.Pattern[str]]:
    if denylist_path is None:
        configured_path = os.environ.get("CHECK_REPO_DENYLIST_FILE")
        if configured_path:
            denylist_path = Path(configured_path)
    if denylist_path is None or not denylist_path.is_file():
        return []
    patterns: list[re.Pattern[str]] = []
    for line in denylist_path.read_text(encoding="utf-8").splitlines():
        term = line.strip()
        if term and not term.startswith("#"):
            patterns.append(re.compile(term, re.IGNORECASE))
    return patterns


def _check_markdown_links(path: Path, content: str, errors: list[str]) -> None:
    for raw_destination in MARKDOWN_LINK_RE.findall(content):
        destination = raw_destination.strip().split(maxsplit=1)[0].strip("<>")
        parsed = urlsplit(destination)
        if parsed.scheme or parsed.netloc or not parsed.path:
            continue
        if destination.startswith("#"):
            continue
        relative_path = unquote(parsed.path)
        target = (path.parent / relative_path).resolve()
        if not target.exists():
            errors.append(
                f"{path.as_posix()}: broken relative Markdown link '{relative_path}'"
            )


def _check_template_parity(root: Path, errors: list[str]) -> None:
    public_template = root / "template"
    package_template = root / "src" / "voice_skill_kit" / "_template"
    if not public_template.is_dir() or not package_template.is_dir():
        errors.append("template parity: public template/ or package _template/ directory is missing")
        return

    def file_map(directory: Path) -> dict[str, Path]:
        return {
            path.relative_to(directory).as_posix(): path
            for path in directory.rglob("*")
            if path.is_file()
        }

    public_files = file_map(public_template)
    packaged_files = file_map(package_template)
    if set(public_files) != set(packaged_files):
        missing_package = sorted(set(public_files) - set(packaged_files))
        missing_public = sorted(set(packaged_files) - set(public_files))
        errors.append(
            "template parity: file sets differ "
            f"(missing package={missing_package}, missing public={missing_public})"
        )
    for relative in sorted(set(public_files) & set(packaged_files)):
        if public_files[relative].read_bytes() != packaged_files[relative].read_bytes():
            errors.append(f"template parity: byte mismatch for {relative}")


def _check_packaging_metadata(root: Path, errors: list[str]) -> None:
    try:
        project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        errors.append(f"pyproject.toml: invalid packaging metadata ({exc})")
        return

    project_metadata = project.get("project", {})
    build_system = project.get("build-system", {})
    license_files = project_metadata.get("license-files", [])
    package_data = project.get("tool", {}).get("setuptools", {}).get("package-data", {})
    if "version" in project_metadata or "version" not in project_metadata.get("dynamic", []):
        errors.append("pyproject.toml: version must be dynamic and sourced from _version.py")
    if project_metadata.get("license") != "MIT":
        errors.append("pyproject.toml: PEP 639 license must be the SPDX identifier MIT")
    if not {"LICENSE", "NOTICE"}.issubset(set(license_files)):
        errors.append("pyproject.toml: license-files must include LICENSE and NOTICE")
    if "License :: OSI Approved :: MIT License" in project_metadata.get("classifiers", []):
        errors.append("pyproject.toml: remove the legacy MIT license classifier")
    if project_metadata.get("dependencies") != []:
        errors.append("pyproject.toml: runtime dependencies must remain empty")
    requires = build_system.get("requires", [])
    if not any(item.startswith("setuptools>=77.0.3") for item in requires):
        errors.append("pyproject.toml: build-system must require setuptools>=77.0.3")
    if not {"_template/*", "_template/agents/*", "_template/references/*"}.issubset(
        set(package_data.get("voice_skill_kit", []))
    ):
        errors.append("pyproject.toml: package-data must include all bundled template globs")

    version_file = root / "src" / "voice_skill_kit" / "_version.py"
    version_match = re.search(
        r'^__version__\s*=\s*["\']([^"\']+)["\']',
        version_file.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    if not version_match:
        errors.append("version parity: _version.py does not define __version__")
        return

    version = version_match.group(1)
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    readme = (root / "README.md").read_text(encoding="utf-8")
    skill_template = root / "template" / "SKILL.md.template"
    template_text = skill_template.read_text(encoding="utf-8") if skill_template.is_file() else ""
    if f"## [{version}]" not in changelog:
        errors.append("version parity: CHANGELOG.md does not start with the package version")
    if version not in readme:
        errors.append("version parity: README.md does not mention the current package version")
    if f'version: "{version}"' not in template_text:
        errors.append("version parity: SKILL.md.template has a different version")


def check_repo(root: Path = ROOT, denylist_path: Path | None = None) -> list[str]:
    errors: list[str] = []
    extra_patterns = _load_denylist(denylist_path)
    files = _walk_files(root, errors)

    for path in files:
        relative_path = path.relative_to(root)
        relative = relative_path.as_posix()
        suffix = path.suffix.lower()

        if path.name == ".env" or suffix in {".pem", ".key"}:
            errors.append(f"{relative}: sensitive filename is not allowed")
        if suffix in FORBIDDEN_SUFFIXES:
            errors.append(f"{relative}: forbidden file suffix '{suffix}'")

        if suffix not in TEXT_SUFFIXES and path.name not in NO_SUFFIX_TEXT:
            continue

        content = path.read_text(encoding="utf-8")
        if "\u2014" in content:
            errors.append(f"{relative}: contains em-dash (U+2014)")
        if "\u2013" in content:
            errors.append(f"{relative}: contains en-dash (U+2013)")
        if EMOJI_RE.search(content):
            errors.append(f"{relative}: contains raw emoji character")

        for label, pattern in GENERIC_PII_PATTERNS:
            if pattern.search(content):
                errors.append(f"{relative}: matched {label}")

        for pattern in extra_patterns:
            if pattern.search(content):
                errors.append(f"{relative}: matched local denylist pattern '{pattern.pattern}'")

        if suffix == ".json":
            try:
                json.loads(content)
            except json.JSONDecodeError as exc:
                errors.append(f"{relative}: invalid JSON ({exc})")

        if suffix == ".md":
            _check_markdown_links(path, content, errors)

    for required_file in ("LICENSE", "NOTICE"):
        path = root / required_file
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            if required_file == "LICENSE":
                required_attribution = (
                    "Abdulrahman Damilare Jimoh",
                    "Veloce Creative",
                )
            else:
                required_attribution = (
                    "Abdulrahman Damilare Jimoh",
                    "Veloce Creative",
                    "https://github.com/veloce-creative",
                )
            missing_attribution = [
                value for value in required_attribution if value not in text
            ]
            if missing_attribution:
                errors.append(
                    f"{required_file}: missing creator/organization attribution: "
                    f"{missing_attribution}"
                )

    _check_template_parity(root, errors)
    _check_packaging_metadata(root, errors)
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check repository hygiene, package parity, JSON validity, and privacy."
    )
    parser.add_argument(
        "--denylist",
        type=Path,
        default=None,
        help="Optional local denylist file containing one regex per line.",
    )
    args = parser.parse_args(argv)

    errors = check_repo(denylist_path=args.denylist)
    if errors:
        for error in errors:
            print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print("PASS: repository hygiene, attribution, template parity, packaging, JSON, and PII checks clean.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
