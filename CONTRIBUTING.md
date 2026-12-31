# Contributing

Thanks for contributing to `personal-voice-skill-kit`.

## Development setup

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
python scripts/check_repo.py
```

## Guidelines

- Keep zero runtime dependencies (Python 3.11+ standard library only).
- Keep all templates, examples, and tests strictly generic and fictional.
- Never commit personal voice logs, real contact details, phone numbers, email addresses, or private brand identifiers.
- Run both the test suite and `python scripts/check_repo.py` before submitting a pull request.
