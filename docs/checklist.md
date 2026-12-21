# The 7-minute rule diet

You do not need to delete useful rules. Move each sentence to the place where it does its best work.

## 1. Measure before you change anything (45 sec)

```bash
python ruleweight.py /path/to/repo
python ruleweight.py /path/to/repo --markdown > ruleweight-before.md
```

Write down the files, line count and characters. If there are no warnings, this guide is optional — go ship something.

## 2. Keep the fails, cut the fiction (2 min)

For each bullet in your primary rule file, ask:

- **Would the agent get this wrong without being told?** If not, it is a tour guide, not a rule.
- **Can it be derived from a formatter, linter, tsconfig, package.json or directory name?** Delete it; the machine already enforces it.
- **Is this background, examples or a changelog?** Move it to `docs/` and leave one pointer.
- **Is this specific to one folder?** Move it to that folder's instruction file (or a scoped skill / rule).

## 3. Make one rule live in one place (90 sec)

When the same non-trivial line appears in multiple instruction files, RuleWeight flags it as repeated guidance. Pick one canonical home:

- **Global ever-green constraints** → root `AGENTS.md` if your agents all read it.
- **Claude-specific behaviour** → `CLAUDE.md` or `.claude/rules/` (sparingly).
- **One directory's conventions** → nested `AGENTS.md` or path-scoped rules.
- **Long how-to / reference** → `docs/` or a skill the agent loads on demand.
- **Enforceable convention** → lint rule or test; let the tool do the nagging.

Do not copy the same text into every client's file because you are unsure which file loads. Pick one primary file and document how your tools discover it.

## 4. Keep commands near the top (45 sec)

Put the three to six commands the agent actually needs near the top: install, dev, test, lint, typecheck. Put constraints next to them. Keep tips and history below or elsewhere. Front-load the things that prevent wrong actions.

## 5. Prefer short, testable bullets (45 sec)

Before: “It is important that we always ensure that the application remains appropriately functional and that tests are considered.”  
After: “Run `npm test` after edits. Report failures exactly.”

Specific verbs, real paths, clear termination criteria. If two rules contradict, remove one or state the exception.

## 6. Check imports and connected files (30 sec)

If your `CLAUDE.md` says `@docs/architecture.md`, that file is part of the loaded footprint. RuleWeight follows those local imports for you. Move reference detail behind an on-demand read if it only matters during some tasks. Do not change a rule just because it is old — keep it if it prevents a real mistake.

## 7. Re-measure, commit, and lock the gain (1 min)

```bash
python ruleweight.py . --markdown > ruleweight-after.md
python -m unittest discover -s tests -p "test_*.py" -v
```

Add a CI step:

```yaml
- run: python ruleweight.py . --strict --exclude examples
```

If you use a different baseline, pin flags in your CI command or a small wrapper script. Save the before/after numbers in the PR. A helpful pull request says **why** each cut is safe.

---

## What to trim first

1. **Repeated lines across files** — the cheapest win, and it removes future drift.
2. **Long examples and history** — move to docs and add a pointer.
3. **Things tools already enforce** — delete from prose.
4. **Directory-specific detail at repository root** — move next to that directory.
5. **Personality and preference prose** — keep what changes behaviour; cut everything else.
6. **Multiple instruction files for the same tool** — pick one source of truth.

## What not to remove

- Real gotchas that are invisible in the codebase.
- Commands and flags that differ from the default.
- Constraints that prevent data loss, security mistakes or destructive operations.
- Anything you cannot verify from a test, the code or a tool.
