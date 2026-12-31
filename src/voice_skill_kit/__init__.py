"""Generic framework and deterministic linter for personal voice agent skills."""

from ._version import __version__
from .clock import get_local_clock, parse_timezone
from .config import DEFAULT_CONFIG, load_voice_config, validate_voice_config
from .linter import audit_plain_words, lint_draft, split_casual_text
from .scaffold import scaffold_voice_skill
from .skill_audit import audit_skill_directory, parse_flat_frontmatter

__all__ = [
    "__version__",
    "DEFAULT_CONFIG",
    "audit_plain_words",
    "audit_skill_directory",
    "get_local_clock",
    "lint_draft",
    "load_voice_config",
    "parse_flat_frontmatter",
    "parse_timezone",
    "scaffold_voice_skill",
    "split_casual_text",
    "validate_voice_config",
]
