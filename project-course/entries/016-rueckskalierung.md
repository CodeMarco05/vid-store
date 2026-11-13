# 016 – Resolution search and rescaling on decode

- **Date:** 2026-11-13
- **Author:** Carlo Derouaux (with Claude Code, Claude Opus 5.5)
- **Story / spec:** Story 8; `docs/specs/08-rueckskalierung.md` (draft, implemented)
- **Commit / MR:** – (not committed yet)
- **Model / mode:** Claude Opus 5.5, agent mode

## Prompt(s)
> Now we need to implement the following parts
>
> Missing functionality
> - Resolution search and rescaling (Story 8). The reference tries the video's own size first, and for the first 3 frames also the standard sizes (4K, 1440p, 1080p, 720p, 480p, 360p and the 4:3 sizes). It scales each with bilinear resize and accepts a size only if the stored width and height match. After that, it resizes every frame back to the stored resolution.
>   - Our decoder only reads frames at their own size and rejects a frame of the wrong size.
>   - So a video that a platform delivers at 720p can't be decoded yet. The reference relies on this for the youtube preset.

(The list was the agent's own answer to "what is missing to match the reference", given back as the task.)

## Context given
Spec 05 (stream, BOOT search), the reference description from entry 015, the current decoder.

## Result
- Spike first (scratchpad): frames shrunk by an independent scaler (swscale) to 720p/480p/360p and scaled back with a numpy bilinear resize decode for `youtube`, `bw-hd` and `color-hd`.
- Spec 08, then tests (red), then code.
- `codec/rescale.py`: `resize_bilinear` (pixel-centre alignment), `candidate_sizes` (own size first, then 16:9 / 4:3 standard sizes within 2 % aspect, smallest first), `RESCALE_SEARCH_FRAMES = 3`.
- `codec/stream.py`: BOOT search tries other sizes only in the first 3 frames and accepts only if the stored size equals the candidate; later frames must have the delivered size and are scaled back to the stored size.
- 485 fast + 6 slow tests green; ruff, mypy strict, 3 import contracts. Slow test: a real `youtube` mp4 re-encoded to 1280×720 and 854×480 at CRF 28 (platform simulation) decodes bit-exactly through the CLI.

## Decision
Adopted. Agent decisions R1–R4 in Spec 08 (numpy resize instead of OpenCV/swscale, 4:3 list and tolerance, delivered size must stay constant, smallest candidates first).

## Agent mistakes or rejected proposals
- First version tried the candidates in list order (4K first): the codec tests went from ~5 s to ~21 s. Noticed from the test duration; candidates are now sorted by area and the test data was made smaller.
- One signature line too long (ruff) and three `type: ignore` comments in the new slow test that mypy reported as unused; fixed.
- **Mutation probe (10 mutations):** 9 caught at once. The "smallest first" order survived (it only affects speed, no result-based test can see it); it is now a spec point (R4) with its own test, then caught.

## Reflection
The platform simulation used our own re-encode (swscale + x264 CRF 28), not a real upload; YouTube's scaler and bitrate may be harsher (Story 6). The search only knows standard sizes, so a custom original resolution cannot be found after scaling. Searching foreign videos costs about 1.3 s (3 frames × 5 sizes up to 4K) – acceptable, but worth measuring for 4K inputs.

## Files changed
`src/vidstore/codec/rescale.py` (new), `src/vidstore/codec/stream.py`, `tests/codec/test_rescale.py` (new), `tests/cli/test_rescale_end_to_end.py` (new), `docs/specs/08-rueckskalierung.md` (new), `docs/{backlog,architektur,steckbrief,tagebuch}.md`, `README.md`, `CLAUDE.md`, `project-course/README.md`, this entry.
