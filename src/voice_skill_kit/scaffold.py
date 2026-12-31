"""Scaffold a new personal voice skill folder from bundled template files."""

from __future__ import annotations

import copy
import json
import re
from importlib.resources import files
from pathlib import Path
from typing import Any

from .clock import parse_timezone
from .config import DEFAULT_CONFIG

SLUG_RE = re.compile(r"^(?=.{1,64}$)[a-z0-9]+(?:-[a-z0-9]+)*$")


def _default_template_dir():
    """Return the template directory bundled inside the installed package."""
    return files("voice_skill_kit").joinpath("_template")


def _template_path(template_root, relative_path: str):
    return template_root.joinpath(*relative_path.split("/"))


def scaffold_voice_skill(
    output_dir: Path,
    *,
    skill_slug: str,
    display_name: str,
    timezone_spec: str = "UTC",
    template_dir: Path | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Create a blank, private-ready voice skill directory from templates."""
    slug = skill_slug.strip().lower()
    if not SLUG_RE.fullmatch(slug):
        raise ValueError(
            f"Invalid skill slug '{skill_slug}'. Use 1 to 64 lowercase letters or digits "
            "with single hyphens between segments."
        )

    cleaned_name = display_name.strip()
    if not cleaned_name:
        raise ValueError("Display name must not be empty.")
    if any(ord(character) < 32 or ord(character) == 127 for character in cleaned_name):
        raise ValueError("Display name must not contain newlines or control characters.")

    _, timezone_label = parse_timezone(timezone_spec)

    template_root = template_dir or _default_template_dir()
    if not template_root.is_dir():
        raise FileNotFoundError("Bundled template directory is missing from the installed package.")

    target_root = output_dir / slug
    if target_root.exists():
        if not target_root.is_dir():
            raise FileExistsError(f"Target path exists and is not a directory: {target_root}")
        if any(target_root.iterdir()) and not force:
            raise FileExistsError(
                f"Target directory is not empty: {target_root}. Use --force to overwrite scaffold files."
            )

    target_root.mkdir(parents=True, exist_ok=True)
    (target_root / "agents").mkdir(parents=True, exist_ok=True)
    (target_root / "references").mkdir(parents=True, exist_ok=True)

    replacements = {
        "{{SKILL_SLUG}}": slug,
        "{{DISPLAY_NAME}}": cleaned_name,
        "{{DISPLAY_NAME_YAML}}": json.dumps(cleaned_name, ensure_ascii=False),
        "{{DISPLAY_DESCRIPTION_YAML}}": json.dumps(
            f"Private communication voice skill for {cleaned_name}.",
            ensure_ascii=False,
        ),
        "{{TIMEZONE}}": timezone_label,
    }
    template_mapping = {
        "SKILL.md.template": "SKILL.md",
        "agents/openai.yaml.template": "agents/openai.yaml",
        "references/modes.template.md": "references/modes.md",
        "references/anti-patterns.template.md": "references/anti-patterns.md",
        "references/calibration-pairs.template.md": "references/calibration-pairs.md",
    }

    created_files: list[str] = []
    for source_relative, target_relative in template_mapping.items():
        source_text = _template_path(template_root, source_relative).read_text(encoding="utf-8")
        for token, value in replacements.items():
            source_text = source_text.replace(token, value)
        destination = target_root / target_relative
        destination.write_text(source_text, encoding="utf-8", newline="\n")
        created_files.append(target_relative)

    config = copy.deepcopy(DEFAULT_CONFIG)
    config["profileName"] = slug
    config["timezone"] = timezone_label
    config_path = target_root / "voice-config.json"
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8", newline="\n")
    created_files.append("voice-config.json")

    return {
        "skillPath": target_root.as_posix(),
        "slug": slug,
        "timezone": timezone_label,
        "files": created_files,
    }
