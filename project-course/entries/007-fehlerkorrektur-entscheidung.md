# 007 – Error correction: decision and spec

- **Date:** 2026-11-13
- **Author:** Marco Brandt (with Claude Code, Sonnet 5.5)
- **Story / spec:** Story 2, `docs/specs/02-fehlerkorrektur.md` (draft)
- **Commit / MR:** see git history (commit "docs: Spec 02 Fehlerkorrektur entwerfen")
- **Model / mode:** Claude Sonnet 5.5, agent mode

## Prompt(s)
> Error correction should also be built in. You may choose what to use, but report back first what you decided. [In the docs decide all missing details yourself and update all docs.]
> Can you also put your workflow, what always has to be updated etc., into the claude.md or agents.md?

## Context given
`docs/projekt-briefing.md`, `docs/architektur.md`, specs 01, existing `domain` modules, `reedsolo` already a dependency.

## Result
- Agent evaluated options and chose **Reed-Solomon over GF(2^8) with `reedsolo`, blocks ≤ 255 bytes, interleaved**. Rejected: Hamming, BCH, LDPC/Turbo, pure repetition (exists as `repeat`), fountain codes across frames (later), own implementation. Quick check of the library: `nsym=32` corrects 16 wrong bytes, 17 raise `ReedSolomonError`, public-domain licence.
- Spec 02 drafted (layout, interface, 5 acceptance criteria, edge-case table, decisions); open questions of spec 01 were decided by the agent (CRC over payload only, 14-byte header, chunk size derived by the caller).
- Workflow and update checklist added to `CLAUDE.md`, `AGENTS.md` and a pointer in `.github/copilot-instructions.md`.

## Decision
Adopted as draft. The decisions are agent decisions and still need confirmation and approval (names + date) by both members. Not an own decision against the agent yet.

## Agent mistakes or rejected proposals
None in this step. Process note: the agent reported the decision in the same turn in which it updated the docs, because it was asked to do both.

## Reflection
RS is the textbook choice and also the one the first attempt used; the risk is that "choose for yourself" lets the agent pick the familiar solution without the team comparing alternatives. The alternatives table in the spec is meant to make that visible.

## Files changed
`docs/specs/02-fehlerkorrektur.md`, this entry, `project-course/README.md`.
