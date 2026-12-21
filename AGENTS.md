# RuleWeight contributor notes

- Python 3.10+ standard library only; do not add runtime dependencies.
- Keep `ruleweight.py` read-only: no network calls, no auto-fixes, no telemetry.
- Keep token language honest: the estimate is characters / 4, not billing advice.
- Run `python -m unittest discover -s tests -p "test_*.py" -v`.
- Self-check with `python ruleweight.py . --strict --exclude examples`.
- User-facing copy should be concise, specific and free of hype.
- Public contact routes live in `CONTACT.md`; keep them in sync when adding a channel.
