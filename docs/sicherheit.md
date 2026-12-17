# Security and stability analysis – vidstore

**As of:** 2026-12-05 · **Author:** Marco Brandt (assignment and evaluation), carried out with the agent (Claude Sonnet 5.5) · **Status:** findings measured; fixing proceeds finding by finding (see the "Status" column and `docs/specs/11-haertung.md`). The analysis itself changed nothing in the product.

## Assignment and approach
Assignment: examine the whole project for places where security problems can arise or the app can crash.
- Read the source of all layers (`domain`, `codec`, `video`, `service`, `cli`, `web` with page, `Dockerfile`, `compose.yaml`, CI).
- Suspicious places were **reproduced with small scripts**, not just suspected. The scripts are not in the repository; each finding is to be recorded as a regression test when it is fixed.
- Tools: `pip-audit` (dependencies), `bandit` (static check), search of the git history for credentials.

**Assumed attackers and mishaps**
1. A **manipulated video file** that someone gives to `decode`/`verify` or to the web UI.
2. **Environment failures**: missing file permissions, full disk, very many jobs.

Out of scope: multi-user operation, exposure to the network, Windows. By Marco's decision (2026-12-05) also not considered: access by foreign web pages in the browser (host/origin/CORS, security headers) as well as login and a warning for `--host`, because the web UI only runs on `localhost`.

## Findings
Severity: **high** = foreign input can force a crash, freeze or data access · **medium** = misuse or failure with some effort · **low** = convenience/hardening.

| ID | Severity | Finding | Status |
|---|---|---|---|
| S1 | high | The decoder builds a list of all missing frames from unchecked values in the video | **fixed** (spec 11) |
| S2 | medium | Results of jobs do not count towards the limit (the disk can fill up) | **fixed** (spec 11) |
| S3 | medium | The overall upload limit can be bypassed with parallel uploads | **fixed** (spec 11) |
| S4 | medium | Queue and job list grow without limit | **fixed** (spec 11) |
| S5 | medium | Control characters in the stored file name reach the terminal | **fixed** (spec 11) |
| S6 | low | The CLI shows a long traceback on operating system errors | **fixed** (spec 11) |
| S7 | low | Jobs cannot be cancelled, no time limit | **fixed** (spec 11; without time limit) |

### S1 – Decoder: memory and time from unchecked values (high)
- **Cause:** The file size is in the META record of the video and is only checked for `>= 0` (`domain/records.py`, `_check_info`). The number of expected data frames follows from it. `_Decoder._finish` and `_Decoder._accept` (`codec/stream.py`) use `self.missing.extend(range(…))` to build a list of **all** missing indices in order to name them in the message (only 10 are shown).
- **Measurement** (profile 480×320, cell 8, 1 bit; the video ends right after the metadata):

| Data frames claimed in the video | Peak memory | Time |
|---|---|---|
| 100,000 | 4.0 MB | 0.05 s |
| 500,000 | 20.0 MB | 0.21 s |
| 2,000,000 | 80.0 MB | 0.83 s |

  That is about **40 bytes per claimed frame**. With a claimed size of 10¹⁵ bytes the measurement ran for over 5 minutes without finishing and was aborted (the list would have far more entries than memory can hold).
- **Second route, not measured separately:** A single DATA frame with a very high index (up to 2³² − 1; a valid CRC and Reed-Solomon are easy for an attacker to produce) leads to the same list in `_accept`. This follows from the code; extrapolated, 4.3 billion entries would be about 170 GB.
- **Effect:** `decode`, `verify` and web jobs can drive a whole machine into swap or crash it. A video of a few hundred KB is enough.
- **Fix (proposal):** only count missing frames (count plus the first 10 indices); reject a DATA index above the number of frames read so far as a `StreamError` (a real stream cannot be further ahead than it is long).

### S2 – Results are unlimited (medium)
- **Measurement** (200 KB of random data, without self-check): `bw-hd` 702,696 B (**3×**), `youtube` 1,172,102 B (**5×**), `color-hd` 2,139,441 B (**10×**). With carrier film (showcase with a synthetic film): 256,200 B of text → 5,865,482 B (**≈ 23×**).
- **Cause:** The limits (1 GB per file, 2 GB in total) only apply to uploads (`Workspace._uploaded_bytes` counts `origin == "upload"`). Results and any number of jobs are free. A manipulated video can also yield more data when decoded than its own size.
- **Effect:** An upload of 1 GB can produce about 10 GB per job; in the container this fills the container's storage.
- **Fix (proposal):** an overall limit for all files in the working folder, a check of free disk space (`shutil.disk_usage`) before starting, end the job with a clear message as soon as the output exceeds the limit.

### S3 – Upload limit can be bypassed with parallel uploads (medium)
- **Measurement:** 5 parallel uploads of 900 B each with an overall limit of 1500 B → **all 5 accepted, 4500 B stored**.
- **Cause:** `Workspace.add_upload` computes the free space once before copying and reserves nothing.
- **Fix (proposal):** reserve space under the lock object (count running uploads), release it after an abort.

### S4 – Queue and job list unlimited (medium)
- **Measurement:** 20,000 waiting jobs were accepted in 0.3 s; `GET /api/jobs` then returned **6.2 MB**, which the page polls every second. Jobs stay in memory until the server ends.
- **Fix (proposal):** at most about 20 waiting jobs (otherwise a message), remove finished jobs by count or time.

### S5 – Control characters in the stored file name (medium)
- **Measurement:** A video with the name `a<ESC>]0;PWNED-TITLE<BEL><ESC>[31mred<ESC>[0m.txt` was decoded by `vidstore decode video.mp4` (without OUTPUT). The output `Restored: …` contains the raw control characters (terminal title and colour are set), and the file was created with this name.
- **Cause:** `_check_info` only forbids `/`, `\` and NUL.
- **Fix (proposal):** reject control characters (U+0000–U+001F, U+007F–U+009F) in names at encode and decode; print names in messages as `repr`.

### S6 – CLI: traceback on operating system errors (low)
- **Measurement:** `vidstore decode v.mp4 ro/out.bin` in a read-only folder: exit 1, **63 lines** of output with a traceback (paths, source lines), no variable values found in the output. An unreadable input file is rejected cleanly by Typer (exit 2).
- **Cause:** `_handled` (`cli/app.py`) only catches `VidstoreError`; `PermissionError`, a full disk and names that are too long pass through.
- **Rating:** first called "medium" in the chat, downgraded to "low" here because only paths and source code are visible.
- **Fix (proposal):** also catch `OSError` (`Error: …`, exit 1), `pretty_exceptions_enable=False`.

### S7 – Jobs cannot be cancelled (low)
- A running job cannot be ended, there is no time limit; a long or manipulated job blocks the queue until the server ends. Compute time grows with the frame count (1 MB with `bw-hd` ≈ 17 s). The time for manipulated videos with very many frames was not measured.
- **Fix (proposal):** check a cancel flag in the progress callback, a "Cancel" button on the page, optionally a time limit.

## Checked and fine
- **Path access:** `/static/../server.py`, `/static/%2e%2e/server.py`, `/static/..%2fserver.py`, `/static/fonts/../../server.py` → all **404**. Files live under a random ID, names are only data (spec 09); invalid IDs → 404.
- **Upload without `Content-Length`:** 5 MB in chunks with a limit of 1000 B → **413**, nothing is left behind. Very long file names: accepted up to 1000 characters, from about 20,000 cleanly rejected as "Invalid multipart data" (400).
- **Page:** no uses of `innerHTML`, `eval`, `document.write`; user data is only inserted as text.
- **Error responses:** always `{"error": …}`, 500 without details; the API documentation (`/docs`) is switched off.
- **Container:** runs without root, contains no sources and no `uv`; Compose binds only `127.0.0.1` and drops all capabilities.
- **Dependencies:** `pip-audit` against the exported `uv.lock` (without development packages): **no known vulnerabilities**. `bandit` (medium and higher): no findings.
- **Credentials:** no findings in the git history (search for `FFX` and `glpat` across all branches, full-text search over the 50 newest states); `authors.local.md` and `.env` are not versioned.
- **Error handling when writing:** `.part` files are removed on every error, an old target is kept (spec 06, tests exist).

## Not checked
- Memory use with manipulated videos with **very large images**, and PyAV/ffmpeg itself as an attack surface (a C library processes foreign videos; protection only through updates in `uv.lock`).
- Decoding time with very many manipulated frames (Reed-Solomon in pure Python, about 0.1 s per frame).
- `pip-licenses` and `gitleaks` (planned for week 8 according to the architecture), the CI configuration and the runner.
- Known risks from earlier steps: Kaniko is archived (no security updates); Starlette recommends `httpx2` for the TestClient, origin not checked (see `CLAUDE.md`).

## Recommended order (the agent's proposal, the team decides)
1. **S1** (crash through a foreign file, small change in the decoder).
2. **S5, S6, S3** (small, independent changes: control characters in the name, CLI errors, upload limit).
3. **S2, S4, S7** (limits for results and queue, cancelling jobs; plan together).

Every fix follows the usual flow: spec, tests (the finding becomes the regression test), code, `just check`, mutation probe.
- **Implementation (spec 11, S1):** `_Missing` in `codec/stream.py` only counts and remembers the first 10 indices; messages unchanged. The proposed extra rule (reject an index above the frame count) was **not** implemented: counting is enough, and the rule could reject real videos with a long gap with a different message. Re-measurement: claimed size 10¹⁵ bytes without data → error after 4 ms, peak memory 1.8 MB; one frame with index 4,294,967,295 → 5 ms, 1.8 MB. Regression tests: `tests/codec/test_stream_limits.py`.
- **Implementation (spec 11, S5):** `is_unsafe_name_char` in `domain/records.py` rejects control characters (C0, DEL, C1), line/paragraph separators and the nine direction switches in names (encode: `InvalidParameterError`, decode: `StreamError`, the message shows the name masked). In the web UI `base_name` replaces such characters in the stored name with `_`. Umlauts, emoji, CJK, the non-breaking space and the zero-width joiner stay allowed. The check by the second agent turned up another crash: invalid UTF-8 in the name caused a `UnicodeDecodeError` in `unpack_meta` instead of a `StreamError` (traceback in the CLI, "internal error" in the web job); also fixed. Regression tests: `tests/domain/test_name_safety.py`, `tests/codec/test_stream_names.py`, `tests/web/test_name_sanitising.py`; additionally `tests/test_source_hygiene.py` against invisible characters in the source.
- **Implementation (spec 11, S6):** `_handled` in `cli/app.py` also catches `OSError` and prints `Error: <reason>: <path>` (exit 1, path with masked control characters); for errors with two paths (rename/replace) both appear (`source -> target`). `serve` checks the address itself before starting (`_check_address` in `web/server.py`), because uvicorn only reports an occupied port in the log and exits with code 3: occupied port → `Error: Address already in use`, invalid host → one `Error:` line, exit 1, without banner. Program errors (not `OSError`) stay visible. Regression tests: `tests/cli/test_cli_os_errors.py`, `tests/cli/test_cli_serve_address.py` (with a port where something is really listening). **Not handled (low, named by the review agent):** `BrokenPipeError` with `… | head` (message plus a Python note when closing stdout), `presets` and `--version` run without the wrapper, and with `decode` into a non-folder the message names the hidden partial file name instead of the target path.
- **Implementation (spec 11, S3):** `Workspace._reserve` counts every chunk under the lock object before it is written (stored uploads + running uploads + chunk against `max_total_bytes`); on completion the bytes move from "running" to "stored" in one step, on abort or error they are released. 5 parallel uploads of 900 B at 1500 B: now 1 accepted (before 5). Messages and limits unchanged. Regression tests: `tests/web/test_workspace_parallel.py`. **Not handled (named by the review agent):** Starlette puts the request body in a temporary file outside the working folder before our code runs; the space there is only limited by the `Content-Length` check (uploads without `Content-Length` bypass it) – belongs to S2.
- **Implementation (spec 11, S2):** new limit for all files in the working folder (`--max-disk-mb`, default 8192) and at least 256 MB of free disk. `Workspace.check_room()` sums all files (including partial files of running jobs); it is called during encode and decode at most every 0.25 s and once more before the result is created; exceeding the limit ends the job with "workspace is full" and cleans up. Uploads count against the same limit. Uploads without `Content-Length` are rejected with 411 and announced oversize with 413 before the content is read (pure ASGI middleware), which also limits the framework's buffer per request. Regression tests: `tests/web/test_workspace_disk.py`, `tests/web/test_disk_limit_api.py`, `tests/web/test_serve_disk.py`. **Not handled (low, named by the review agent):** The framework's buffer (system folder) grows to up to n × upload limit with n parallel uploads; the announced length per request is limited, the sum is not. The middleware checks the plain path and ignores a path prefix behind a proxy (local use only).
- **Implementation (spec 11, S4):** `JobRunner(max_queued=20, max_finished=50)`: the 21st waiting job is rejected with `QueueFullError` (HTTP 429, message "too many waiting jobs (20); wait until some have finished"); after every job ends, the oldest finished jobs beyond 50 are removed (waiting and running ones never). A removed job returns 404, the job list stays limited. Regression tests: `tests/web/test_jobs_limits.py`.
- **Implementation (spec 11, S7):** jobs can be cancelled: waiting ones immediately, running ones at the next progress call (at most one frame later; the first hash pass of `encode` reports no progress). The exception runs through the transcoder and web layer, partial files are removed as with any error; status `cancelled`, a "Cancel" button on the page, `POST /api/jobs/{id}/cancel` (404 unknown, 409 finished). A time limit was deliberately not introduced (cancelling by hand is enough for local use). Regression tests: `tests/web/test_jobs_cancel.py`.
