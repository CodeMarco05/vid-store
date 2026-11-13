# AGENTS.md

Tool-independent instructions for any coding agent in this repo. Keep short. Hard rules need automatic checks; this file only steers softly.
Full course requirements: `requirements.md`. Claude-specific context: `CLAUDE.md`.

## Project
WP057 "Software mit KI entwickeln" – portfolio exam. Team of two. **Candidate idea: vidstore (unconfirmed)** – read `docs/projekt-briefing.md` for concept, layers, flows, rules and lessons.
The human owns architecture, specification and acceptance. The agent proposes, the team decides.

## Structure
```
README.md                 run/test commands + Definition of Done
AGENTS.md / CLAUDE.md     agent instructions
requirements.md           consolidated course requirements
docs/
  projekt-briefing.md       project knowledge base for agent sessions
  steckbrief.md  backlog.md  architektur.md  tagebuch.md
  specs/<Nr>-<kurzname>.md   one spec per story
  adr/NNN-*.md               optional decision records
project-course/           our running log: what we asked, what happened (see its README)
.github/copilot-instructions.md
src/    tests/            (stack TBD)
```

## Commands
Stack (see `docs/architektur.md`): Python 3.13, uv, just, Typer, numpy, PyAV (bundled ffmpeg), reedsolo, msgspec; pytest/Hypothesis, ruff, mypy, import-linter.
Planned (created in the walking skeleton): `just setup`, `just check` (the one check command: lint+types+architecture+fast tests), `just test-all`, `uv run vidstore ...`. Keep README and CI identical.

## Architecture rules (adapt to stack once chosen)
- Domain logic is pure and independent of web and DB.
- DB access only in the repository layer; parameterised queries only.
- Money as integer cents / Decimal, never float.
- No new dependencies without discussion; verify each exists, is needed, current, and its licence.
- No empty/blanket catch blocks, no swallowed errors, no `orElse(null)`-style fixes.
- No secrets in code or repo; never read or expose `.env`.
- Validate all input (length, format, range); no stack traces in user-facing errors.

## Workflow
1. Spec first: change spec -> team approves -> tests -> code. A spec with open questions is not approved.
2. Small vertical steps (story = through all layers). Do not generate more than two people can review and explain.
3. **Never modify test files** unless explicitly asked; if a test fails, the spec decides, not a re-prompt.
4. **Never weaken checks** (`@Disabled`, `# noqa`, `skipTests`, `allow_failure`, lowered coverage, looser lint).
5. Do not change files outside the task's scope.
6. Do not commit unless the user says so.

## Definition of Done
- [ ] All acceptance criteria met and proven by tests
- [ ] Lint + tests green with one command (locally and CI)
- [ ] Both team members read the code and can explain it
- [ ] Rejected/adjusted agent proposals noted (tagebuch + decision log)
- [ ] Steckbrief, backlog, architecture still correct or updated
- [ ] `project-course/` entry written
