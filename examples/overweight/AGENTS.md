# Repository agent notes

These short notes apply to the whole repository.

- Always verify behavior with a focused automated test before reporting that any task is complete.
- Prefer small reviewable diffs and explain every behavior change in the pull request description.
- Never commit .env files, access tokens, private keys, or customer data to the repository history.
- Use the project package manager and lockfile; do not switch package managers halfway through a task.
- Run lint, type checks, and the relevant test suite after the final edit instead of assuming they pass.
- Read surrounding code before editing so local patterns and existing helper functions are reused.
- Keep comments focused on why a non-obvious decision was made instead of restating the code.
- When a command fails, inspect the full error and gather evidence before proposing another fix.
- Do not rewrite unrelated modules or upgrade dependencies that are outside the agreed scope.
- Ask before changing database schemas, authentication rules, payment code, or deployment settings.
- Preserve public APIs unless the task explicitly requires a breaking change and migration notes.
- Use descriptive names and keep functions small enough to test without extra mocking.
- Update the README or inline docs when a user-facing command, option, or workflow changes.
- If the requirements are ambiguous, state your assumption and confirm it before building further.
- Report what was verified, what was not verified, and any remaining risk in the final summary.

Run `python -m unittest discover -s tests` after Python changes.
For frontend changes, run `npm test -- --runInBand` and `npm run lint`.
Keep pull requests under roughly 400 changed lines unless a migration requires more.
