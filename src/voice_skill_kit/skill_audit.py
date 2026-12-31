"""Structural and privacy auditor for personal voice skill directories."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REQUIRED_FRONTMATTER_KEYS = {"name", "description", "version", "license"}

PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("PHONE_NUMBER", re.compile(r"\+\d{1,3}[\s-]?\d{3}[\s-]?\d{3}[\s-]?\d{4}")),
    ("EMAIL_ADDRESS", re.compile(r"[A-Za-z0-9._%+-]+@(?:gmail|yahoo|outlook|hotmail)\.com", re.I)),
    ("SECRET_ASSIGNMENT", re.compile(r"(?:password|passwd|api[_-]?key|secret[_-]?key|bearer)\s*[:=]\s*['\"]?[A-Za-z0-9_@$!%*?&.-]{8,}", re.I)),
)


def parse_flat_frontmatter(text: str) -> dict[str, str]:
    """Parse strict flat YAML frontmatter starting at byte 0 of SKILL.md."""
    lines = text.splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("SKILL.md must begin with '---' frontmatter fence at line 1.")
    try:
        end_idx = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("SKILL.md frontmatter is missing closing '---' fence.") from exc

    parsed: dict[str, str] = {}
    for line in lines[1:end_idx]:
        match = re.fullmatch(r"([a-z_]+):\s*(.+)", line)
        if not match:
            raise ValueError(f"Invalid flat frontmatter line: {line!r}")
        raw_val = match.group(2)
        if raw_val.startswith('"'):
            parsed[match.group(1)] = json.JSONDecoder().decode(raw_val)
        elif raw_val.startswith("'") and raw_val.endswith("'"):
            parsed[match.group(1)] = raw_val[1:-1].replace("''", "'")
        else:
            parsed[match.group(1)] = raw_val
    return parsed


def audit_skill_directory(skill_dir: Path) -> dict[str, Any]:
    """Check metadata, linked reference files, dash bans, and basic PII patterns."""
    errors: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return {"valid": False, "errors": ["MISSING_SKILL_MD: SKILL.md not found."], "referencesChecked": 0}

    skill_text = skill_md.read_text(encoding="utf-8")
    try:
        frontmatter = parse_flat_frontmatter(skill_text)
        missing_keys = REQUIRED_FRONTMATTER_KEYS - set(frontmatter.keys())
        if missing_keys:
            errors.append(f"FRONTMATTER_MISSING_KEYS: {sorted(missing_keys)}")
    except ValueError as exc:
        errors.append(f"FRONTMATTER_ERROR: {exc}")

    if "\u2014" in skill_text:
        errors.append("SKILL_MD_EM_DASH: contains U+2014.")
    if "\u2013" in skill_text:
        errors.append("SKILL_MD_EN_DASH: contains U+2013.")

    refs = sorted(set(re.findall(r"references/([a-z0-9._-]+\.md)", skill_text)))
    scan_files = [skill_md]
    for ref_name in refs:
        ref_path = skill_dir / "references" / ref_name
        if not ref_path.is_file():
            errors.append(f"MISSING_REFERENCE: references/{ref_name}")
            continue
        scan_files.append(ref_path)

    for target in scan_files:
        content = target.read_text(encoding="utf-8")
        for label, pattern in PII_PATTERNS:
            if pattern.search(content):
                errors.append(f"PII_DETECTED ({label}): {target.name}")

    return {
        "valid": len(errors) == 0,
        "referencesChecked": len(refs),
        "errors": errors,
    }
