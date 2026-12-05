# 021 – Security and stability analysis (measured findings S1–S7)

- **Date:** 2026-12-05
- **Author:** Marco Brandt (with Claude Code, Claude Sonnet 5.5)
- **Story / spec:** Story 13 (new, hardening); `docs/sicherheit.md`; no spec yet (one per fix)
- **Commit / MR:** – (not committed; no push, as Marco asked)
- **Model / mode:** Claude Sonnet 5.5, agent mode

## Prompt(s)
> Please look over the whole project if there are any options where security issues occour or other parts from the app can cause crashes.

## Context given
The whole repository (all layers, web UI page, Dockerfile, compose, CI), the earlier open points in `CLAUDE.md`.

## Result
- Read all source files of `domain`, `codec`, `video`, `service`, `cli`, `web` and the page script; reproduced suspicious spots with small scripts instead of only suspecting them (scripts stayed in the scratchpad, not in the repository).
- 7 findings: 1 high, 4 medium, 2 low (details, numbers and proposed fixes in `docs/sicherheit.md`):
  - S1 (high): the decoder lists all missing frame indices; the file size in the video is unchecked. Measured about 40 bytes per claimed frame (2 million claimed frames = 80 MB); a claim of 10^15 bytes hung for more than 5 minutes.
  - S2–S5 (medium): results are not limited (3x to 10x the input, about 23x with a carrier film); parallel uploads exceeded the total limit (4500 B stored for a 1500 B limit); 20,000 queued jobs accepted in 0.3 s (6.2 MB job list polled every second); control characters in the stored name reached the terminal.
  - S6–S7 (low): traceback of 63 lines on OS errors in the CLI; jobs cannot be cancelled.
- Held up: static path traversal (4 variants 404), chunked upload limit (413), no HTML injection points in the page, `pip-audit` (no known vulnerabilities), `bandit` (no findings at medium or above), no secrets in the git history.
- Documentation: `docs/sicherheit.md` (new), backlog Story 13, steckbrief risk and change log, architecture cross-reference, `CLAUDE.md` open points, diary draft, this entry. No code changed.

## Decision
Findings S1–S7 adopted as measured. **Decision against two agent findings:** the first version of the analysis also had "web UI checks neither `Host` nor `Origin`, no security headers" (rated high) and "no warning for `--host`, no login". Marco ruled both out because the web UI only runs on localhost; they were deleted from the analysis, the backlog, the steckbrief and the open points, and the remaining findings were renumbered (old S3–S8 became S2–S7). **Still open:** order and scope of the fixes (agent suggests S1 first); nothing was fixed in this step. Severity of the CLI traceback (now S6) was lowered from medium (chat) to low in the document, with the reason noted there.

## Agent mistakes or rejected proposals
- **First measurement hung:** the script claimed a file size of 10^15 bytes, so the decoder tried to build a list of billions of entries (more than 5 minutes). The "fixed" second script still contained the same size and hung again; only the third script, with small sizes, gave numbers. The hang itself became finding S1.
- `timeout` does not exist on macOS, and an unquoted command stored in a variable is not split by zsh (the same slip as in entry 020), so two measurement blocks produced no output and were repeated.
- In the chat summary the agent said that a single frame with a very high index "has the same effect"; this was derived from the code, not measured. The document says so, and gives the 170 GB figure only as an extrapolation.
- **Rejected finding:** the agent rated the missing `Host`/`Origin` check as one of two high findings; the team does not consider it relevant for a tool that only runs locally.

## Reflection
Measuring found things reading did not settle (the real cost per frame, that parallel uploads exceed the limit by 3x). The weakest spot is that the measurement scripts are not part of the repository: until each finding is turned into a regression test during the fix, the numbers can only be repeated by hand. The analysis also shows that our "stream is validated" claim only held for the content of frames, not for the sizes the stream announces. The threat model is deliberately narrow: only local use through `localhost`. Not covered: very large frames in manipulated videos, ffmpeg as an attack surface, decode time for hours of crafted frames, `pip-licenses` and `gitleaks` (planned for week 8).

## Files changed
`docs/sicherheit.md` (new), `docs/backlog.md`, `docs/steckbrief.md`, `docs/architektur.md`, `docs/tagebuch.md`, `CLAUDE.md`, `project-course/README.md`, this entry.
