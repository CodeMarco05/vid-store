# CLAUDE.md

Context for Claude Code. Tool-independent rules live in `AGENTS.md` (read it too). Full course requirements: `requirements.md`.

## What this project is
Portfolio exam WP057 "Software mit KI entwickeln" (Nordakademie). A team of two builds a small software product by agent-assisted development. Project phase: weeks 4–8, presentation + live demo in week 9.
Grading: 60 % software project · 30 % documentation with AI reflection (incl. `docs/tagebuch.md`) · 10 % presentation. **Each person is graded individually.**

**Core principle:** the human stays responsible for architecture, specification and acceptance. You propose; the team decides. Never present "the AI did it" as justification.

## What we build
**Candidate idea: `vidstore` (file <-> mp4 video of pixel grids, survives re-encoding). Not yet confirmed by the team.** Full briefing (concept, layers, what lives where, flows, CLI, rules, story order, lessons, open decisions): **`docs/projekt-briefing.md` – read it first.** An earlier attempt at this idea was discarded after feedback; its code/history is deliberately NOT in this repo and must not be copied. Do not start implementing before the team confirms the idea and the persistent-data question (briefing §9). Any idea must have:
1. Persistent data (e.g. SQLite)
2. ≥ 3 testable business rules with edge cases
3. Runs locally: build, test and start with one documented command

Scope: lean and clean beats large and uncontrolled. Core in ~2 weeks, whole thing ~5 weeks. Avoid a plain "Kartei"/Leitner rebuild (lecture example, graded average).
Language: course artifacts (docs) are German; keep file names as in the course. Code identifiers: descriptive and conventional.

## Deliverables (see requirements.md §2)
- By start of week 5 (submitted in Moodle): GitLab repo link, `docs/steckbrief.md`, `docs/architektur.md`.
- Also in repo by week 5: `docs/backlog.md` with MVP line, `.github/copilot-instructions.md`, Definition of Done, walking skeleton (builds/tests/starts with one command, green), `docs/tagebuch.md` with first entries.
- Final: working product, README with run/test commands, `docs/specs/<Nr>-<kurzname>.md` per story, test suite (one command), security analysis reflected in product, documentation with per-person AI reflection, diary as annex, demo.

Templates (already created, still placeholders): `docs/steckbrief.md`, `docs/backlog.md`, `docs/architektur.md`, `docs/tagebuch.md`, `docs/specs/_template.md`.

## How we work (process you must follow)
1. **Spec-driven:** clarify -> spec (`docs/specs/`) -> team approval -> tests -> code. Behaviour changes start in the spec. A spec with open questions is not approved.
2. **Clarify before building:** ask questions (max ten) about target group, functions, rules, scope before proposing solutions. For architecture, name two alternatives and the three biggest risks; the team picks.
3. **Small vertical steps**, story 0 = walking skeleton. Never generate more than two people can review and explain.
4. **Review discipline** for every change: diff first, test files first, new dependencies, error classes (invented APIs, missing edge cases, swallowed errors, adapted tests), check against spec.
5. **Tests encode the spec.** Do not edit test files unless explicitly asked. Never skip/disable/weaken tests, lint or CI.
6. Security: parameterised queries, output escaping, input validation, no secrets/`.env`, check every dependency (exists, needed, current, licence), no stack traces to users.
7. Money as exact amounts, never float.

## Documentation duty (important)
After **each addition/step**, write an entry in `project-course/entries/NNN-<kurzname>.md` (template there) and update the index in `project-course/README.md`: prompt, context, result, decision (adopted/adapted/rejected + why), agent mistakes/rejected proposals, reflection, files changed. Never retroactively polish earlier entries.
Also propose a draft for `docs/tagebuch.md` (the human author writes/approves it under their own name) and, for architecture decisions, a row in the decision log in `docs/architektur.md`.
The diary needs: 2–3 entries/week, author per entry, commit reference, at least one decision deliberately against an agent proposal, concrete reflection on limits of our own project. Point these out when relevant.

## Git rules
- **Do not commit, push or stage unless the user explicitly says so.** (The user will say when.)
- When committing: each person commits under their own name; mark the partner with `Co-authored-by:` when working on one machine. Follow the agreed message convention (imperative, `type: description`).
- Record commit hashes in `project-course/` entries and the diary after the commit.

## Open points
- Confirm idea + persistent-data criterion (briefing §9), team names, tech stack, build/test/check command, CI (`.gitlab-ci.yml`), README rewrite (currently the GitLab default).
- Week 5–8 handouts not available; re-check security/licence requirements against the week-8 handout.
- Submission deadline for week 5: check Moodle.
