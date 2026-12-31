"""Structural, privacy, and reference-integrity auditor for skill directories."""

from __future__ import annotations

import json
import re
from pathlib import Path, PurePosixPath
from typing import Any

from .config import load_voice_config

REQUIRED_FRONTMATTER_KEYS = {"name", "description", "version", "license"}
REFERENCE_LINK_RE = re.compile(r"references/([^\x60\s)<>]+)")

PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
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
    (
        "SECRET_ASSIGNMENT",
        re.compile(
            r"(?:password|passwd|api[_-]?key|secret[_-]?key|bearer)\s*[:=]\s*"
            r"['\"]?[A-Za-z0-9_@$!%*?&.-]{8,}",
            re.IGNORECASE,
        ),
    ),
)


def parse_flat_frontmatter(text: str) -> dict[str, str]:
    """Parse strict flat YAML frontmatter starting at byte 0 of SKILL.md."""
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("SKILL.md must begin with '---' frontmatter fence at line 1.")
    try:
        end_index = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("SKILL.md frontmatter is missing closing '---' fence.") from exc

    parsed: dict[str, str] = {}
    for line in lines[1:end_index]:
        match = re.fullmatch(r"([a-z_]+):\s*(.+)", line)
        if not match:
            raise ValueError(f"Invalid flat frontmatter line: {line!r}")
        key, raw_value = match.groups()
        if raw_value.startswith('"'):
            try:
                parsed[key] = json.JSONDecoder().decode(raw_value)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid quoted frontmatter value for '{key}'.") from exc
        elif raw_value.startswith("'") and raw_value.endswith("'"):
            parsed[key] = raw_value[1:-1].replace("''", "'")
        else:
            parsed[key] = raw_value
    return parsed


def _scan_privacy(content: str, path: Path, errors: list[str]) -> None:
    for label, pattern in PII_PATTERNS:
        if pattern.search(content):
            errors.append(f"PII_DETECTED ({label}): {path.as_posix()}")


def audit_skill_directory(skill_dir: Path) -> dict[str, Any]:
    """Check metadata, reference integrity, dash bans, config validity, and PII."""
    errors: list[str] = []
    skill_path = skill_dir / "SKILL.md"
    if not skill_path.is_file():
        return {
            "valid": False,
            "errors": ["MISSING_SKILL_MD: SKILL.md not found."],
            "referencesChecked": 0,
        }

    skill_text = skill_path.read_text(encoding="utf-8")
    try:
        frontmatter = parse_flat_frontmatter(skill_text)
        missing_keys = REQUIRED_FRONTMATTER_KEYS - set(frontmatter)
        if missing_keys:
            errors.append(f"FRONTMATTER_MISSING_KEYS: {sorted(missing_keys)}")
    except ValueError as exc:
        errors.append(f"FRONTMATTER_ERROR: {exc}")

    if "\u2014" in skill_text:
        errors.append("SKILL_MD_EM_DASH: contains U+2014.")
    if "\u2013" in skill_text:
        errors.append("SKILL_MD_EN_DASH: contains U+2013.")
    _scan_privacy(skill_text, skill_path, errors)

    references_dir = skill_dir / "references"
    linked_references: set[str] = set()
    references_checked = 0
    unique_references = {
        raw_reference.rstrip(".,;:!?]")
        for raw_reference in REFERENCE_LINK_RE.findall(skill_text)
    }
    for reference in sorted(unique_references):
        linked_references.add(reference)
        reference_path = PurePosixPath(reference)
        if (
            len(reference_path.parts) != 1
            or reference_path.is_absolute()
            or ".." in reference_path.parts
            or reference != reference.lower()
            or reference_path.suffix != ".md"
        ):
            errors.append(f"REFERENCE_PATH_MISMATCH: references/{reference}")
            continue
        target = references_dir / reference
        if not target.is_file():
            errors.append(f"MISSING_REFERENCE: references/{reference}")
            continue
        references_checked += 1

    reference_files = (
        sorted(path for path in references_dir.rglob("*") if path.is_file())
        if references_dir.is_dir()
        else []
    )
    for reference_file in reference_files:
        relative = reference_file.relative_to(references_dir).as_posix()
        if relative != relative.lower() or len(PurePosixPath(relative).parts) != 1:
            errors.append(f"REFERENCE_PATH_MISMATCH: references/{relative}")
        if relative not in linked_references:
            errors.append(f"ORPHAN_REFERENCE: references/{relative}")

        if reference_file.suffix.lower() == ".md":
            content = reference_file.read_text(encoding="utf-8")
            if "\u2014" in content:
                errors.append(f"REFERENCE_EM_DASH: references/{relative}")
            if "\u2013" in content:
                errors.append(f"REFERENCE_EN_DASH: references/{relative}")
            _scan_privacy(content, reference_file, errors)

    config_path = skill_dir / "voice-config.json"
    if config_path.exists():
        if not config_path.is_file():
            errors.append("VOICE_CONFIG_INVALID: voice-config.json must be a regular file.")
        else:
            try:
                load_voice_config(config_path)
                _scan_privacy(config_path.read_text(encoding="utf-8"), config_path, errors)
            except (OSError, ValueError, TypeError) as exc:
                errors.append(f"VOICE_CONFIG_INVALID: {exc}")

    return {
        "valid": len(errors) == 0,
        "referencesChecked": references_checked,
        "errors": errors,
    }
