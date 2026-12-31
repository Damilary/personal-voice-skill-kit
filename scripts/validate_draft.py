#!/usr/bin/env python3
"""Standalone zero-dependency CLI wrapper for linting personal voice drafts.

Drop this file into a private voice skill folder alongside `voice-config.json`
when you want local deterministic validation without installing the full package.
"""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if SRC_DIR.is_dir():
    sys.path.insert(0, str(SRC_DIR))

from voice_skill_kit.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
