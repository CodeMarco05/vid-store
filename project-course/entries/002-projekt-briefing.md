# 002 – Briefing from the discarded first attempt

- **Date:** 2026-11-13
- **Author:** Marco (with Claude Code, Sonnet 5.5)
- **Story / spec:** none (preparation)
- **Commit / MR:** not committed yet
- **Model / mode:** Claude Sonnet 5.5, agent mode

## Prompt(s)
> Look into documents/software-entwicklung-pp – a project we started earlier. It should not count (feedback: start over). To keep this project clean, leave the restart out and write the specs, what should be where and what should happen where into a file for Claude, so other sessions can build this better. First commit what we did, co-authored by Carlo Derouaux and the model.

## Context given
Old project folder (steckbrief, architektur, plan, backlog, spec 10, diary, pyproject, file tree). Read only; nothing copied.

## Result
- First commit `c5db361` (scaffold) with both co-author trailers.
- New `docs/projekt-briefing.md`: concept, target layer layout, flows, CLI, testable rules, stack, story order, open decisions, lessons learned. `CLAUDE.md`/`AGENTS.md` point to it.

## Decision
Adopted as knowledge base, not as decision. I treated vidstore as a *candidate* idea because the request did not say explicitly that it is the new idea. The old project had no database, which conflicts with the course criterion "persistent data"; reasons for the feedback are unknown -> flagged as open decision (briefing §9) instead of choosing for the team.

## Agent mistakes or rejected proposals
Interpreting "leave the restart out" as "do not carry over code/history/diary" was an assumption; to be confirmed by the user.

## Reflection
Carrying over lessons without carrying over code keeps the history clean but risks silently repeating undocumented decisions; the briefing makes them explicit so the team can accept or reject each one.

## Files changed
`docs/projekt-briefing.md` (new), `CLAUDE.md`, `AGENTS.md`, `project-course/README.md`, `project-course/entries/002-projekt-briefing.md`.
