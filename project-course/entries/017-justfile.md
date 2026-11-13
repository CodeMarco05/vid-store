# 017 – justfile: grouped commands, film transform, showcases

- **Date:** 2026-11-13
- **Author:** Carlo Derouaux (with Claude Code, Claude Opus 5.5)
- **Story / spec:** Story 0 (one documented command), Story 9 (usage/demo); no spec (tooling)
- **Commit / MR:** – (not committed yet)
- **Model / mode:** Claude Opus 5.5, agent mode

## Prompt(s)
> Now please fill the just file with commands to run and use the cli. A bit like this:
> [a complete example justfile: carrier variable from `CARRIER`, groups "1 video" (video, video-youtube, video-color, video-4k, decode, verify, info, presets, run), "2 film transform" (transform, transform-color, transform-subtle, transform-strong, transform-youtube), "3 showcase" (sample-text, showcase-* that encode, decode and compare, showcase-all), "4 development" (check, setup, test, test-fast, coverage, lint, fmt, typecheck, arch, build with PyInstaller, test-binary, clean), private helpers]
> but it can be less complex if you want or have the main parts of the application.

## Context given
Current `justfile` (CI uses `lint`, `types`, `arch`, `test-ci`, `check`), the CLI options, `.gitlab-ci.yml`.

## Result
- `justfile` rewritten in four groups, close to the example. Recipes CI depends on kept with the same names (`types` instead of `typecheck`).
- Adapted to our CLI: `--color 3` (not `color`), `info` only for files, `decode` without OUTPUT allowed; `build`/`test-binary` left out (PyInstaller not a dependency yet, Story 9).
- `scripts/make_sample.py`: deterministic sample text sized for N seconds of carrier video, and a synthetic moving film as carrier; showcases create both when missing. `sample/` is gitignored. 7 tests (`tests/scripts/`); mypy now also checks `scripts/`.
- Every recipe was run once: `just showcase-all` from an empty `sample/` (7 videos, all restored bit-exactly, `cmp`, about 83 s), plus `decode` without OUTPUT, `verify` (match / no match), `info --carrier`, `presets`, missing carrier film, output = film.
- README and architecture command tables updated; two stale statements fixed (slow tests do not need the ffmpeg CLI; `just build` does not exist yet).

## Decision
Adapted (see Result). Showcase text sizes made smaller than the example (5 s of carrier video, 30 KB for the plain/youtube videos) to keep `showcase-all` around 1.5 min.

## Agent mistakes or rejected proposals
- `scripts/make_sample.py` was written before its tests (tooling, not product code); the tests passed at once, so they were never seen red.
- A check run from a foreign working directory failed (`uv` found no project there); this was a mistake in the agent's test setup, not in the justfile. Documented instead: run `just` from the project folder.
- `just fmt` stopped early: `ruff check --fix` rewrote a word list into a 342-character line and then failed on its length, so `ruff format` never ran. The `fmt` recipe now continues after remaining lint findings and always formats.

## Reflection
Running every recipe once found the `fmt` problem that no test covers. The showcases only prove our own round trip with a synthetic film; a real film and a platform upload are still open (Story 6). Recipes run in the project folder, so relative paths in `just` calls are relative to it, not to the caller's folder.

## Files changed
`justfile`, `scripts/make_sample.py` (new), `tests/scripts/` (new), `.gitignore`, `README.md`, `docs/architektur.md`, `docs/tagebuch.md`, `project-course/README.md`, this entry.
