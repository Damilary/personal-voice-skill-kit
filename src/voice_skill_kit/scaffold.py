"""Scaffold a new personal voice skill folder from template files."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .clock import parse_timezone
from .config import DEFAULT_CONFIG

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")


def _default_template_dir() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "template"


def scaffold_voice_skill(
    output_dir: Path,
    *,
    skill_slug: str,
    display_name: str,
    timezone_spec: str = "UTC",
    template_dir: Path | None = None,
) -> dict[str, Any]:
    """Create a blank, private-ready voice skill directory from templates."""
    slug = skill_slug.strip().lower()
    if not SLUG_RE.match(slug):
        raise ValueError(
            f"Invalid skill slug '{skill_slug}'. Use lowercase letters, digits, and hyphens only."
        )
    # Validate timezone specification upfront.
    _, tz_label = parse_timezone(timezone_spec)

    tpl_root = template_dir or _default_template_dir()
    if not tpl_root.is_dir():
        raise FileNotFoundError(f"Template directory not found: {tpl_root}")

    replacements = {
        "{{SKILL_SLUG}}": slug,
        "{{DISPLAY_NAME}}": display_name.strip(),
        "{{TIMEZONE}}": tz_label,
    }

    target_root = output_dir / slug
    (target_root / "agents").mkdir(parents=True, exist_ok=True)
    (target_root / "references").mkdir(parents=True, exist_ok=True)

    mapping = {
        "SKILL.md.template": "SKILL.md",
        "agents/openai.yaml.template": "agents/openai.yaml",
        "references/modes.template.md": "references/modes.md",
        "references/anti-patterns.template.md": "references/anti-patterns.md",
        "references/calibration-pairs.template.md": "references/calibration-pairs.md",
    }

    created_files: list[str] = []
    for src_rel, dst_rel in mapping.items():
        text = (tpl_root / src_rel).read_text(encoding="utf-8")
        for token, value in replacements.items():
            text = text.replace(token, value)
        dst = target_root / dst_rel
        dst.write_text(text, encoding="utf-8")
        created_files.append(dst_rel)

    cfg = dict(DEFAULT_CONFIG)
    cfg["profileName"] = slug
    cfg["timezone"] = tz_label
    cfg_path = target_root / "voice-config.json"
    cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    created_files.append("voice-config.json")

    return {
        "skillPath": target_root.as_posix(),
        "slug": slug,
        "timezone": tz_label,
        "files": created_files,
    }
