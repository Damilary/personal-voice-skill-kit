#!/usr/bin/env python3
"""Thin repository wrapper for the installed voice_skill_kit CLI.

Install personal-voice-skill-kit before running this wrapper. For an installed
command, use voice-kit lint or python -m voice_skill_kit lint directly.
"""

from voice_skill_kit.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
