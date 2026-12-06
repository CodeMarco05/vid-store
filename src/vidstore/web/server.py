"""Local web UI: FastAPI app over the workspace, the job runner and the shared service.

``create_app`` builds the app (tests use it directly); ``serve`` runs it with uvicorn and
removes the temporary workspace when the server stops. Errors are always ``{"error": ...}``
with a 4xx status, never a stack trace. Spec: docs/specs/09-weboberflaeche.md
"""

import logging
import mimetypes
import re
import socket
import time
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

import uvicorn
from fastapi import FastAPI, File, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

from vidstore.domain.capacity import check_usable, payload_per_frame, plan
from vidstore.domain.errors import InvalidParameterError, VidstoreError
from vidstore.domain.profiles import (
    DEFAULT_PRESET,
    DEFAULT_STRENGTH,
    LIMITS,
    PRESETS,
    STRENGTH_MAX,
    STRENGTH_MIN,
    Profile,
    check_strength,
    resolve_profile,
)
from vidstore.domain.records import is_unsafe_name_char
from vidstore.service.pipeline import Carrier
from vidstore.service.transcoder import VideoTranscoder
from vidstore.web.jobs import (
    Job,
    JobAlreadyFinishedError,
    JobOutcome,
    JobRunner,
    QueueFullError,
    Report,
    estimate_remaining,
)
from vidstore.web.workspace import StoredFile, TooLargeError, UnknownFileError, Workspace

STATIC = Path(__file__).parent / "static"

# Minimal container images ship no system MIME table; register the font type explicitly.
mimetypes.add_type("font/ttf", ".ttf")
_MULTIPART_OVERHEAD = 64 * 1024
_CHECK_INTERVAL = 0.25  # seconds between two checks of the workspace limits during a job
_MIN_FREE_BYTES = 256 * 1024 * 1024  # the disk must keep this much free space
_log = logging.getLogger(__name__)


# --- request bodies ------------------------------------------------------------------------


class Settings(BaseModel):
    """Profile settings, like the CLI options; ``None`` keeps the preset's value."""

    preset: str = DEFAULT_PRESET
    color_bits: int | None = None
    cell_size: int | None = None
    width: int | None = None
    height: int | None = None
    fps: int | None = None
    repeat: int | None = None
    nsym: int | None = None


class InfoRequest(Settings):
    file_id: str
    carrier: bool = False


class EncodeRequest(Settings):
    kind: Literal["encode"]
    file_id: str
    carrier_id: str | None = None
    strength: int | None = None
    verify: bool = True
    output_name: str | None = None


class DecodeRequest(BaseModel):
    kind: Literal["decode"]
    file_id: str
    output_name: str | None = None


class VerifyRequest(BaseModel):
    kind: Literal["verify"]
    file_id: str
    video_id: str


JobRequest = Annotated[EncodeRequest | DecodeRequest | VerifyRequest, Field(discriminator="kind")]


# --- helpers -------------------------------------------------------------------------------


def _profile(settings: Settings, carrier: bool) -> Profile:
    profile = resolve_profile(
        settings.preset,
        color_bits=settings.color_bits,
        cell_size=settings.cell_size,
        width=settings.width,
        height=settings.height,
        fps=settings.fps,
        repeat=settings.repeat,
        nsym=settings.nsym,
        carrier=carrier or None,
    )
    check_usable(profile)
    return profile


def _profile_json(profile: Profile) -> dict[str, Any]:
    return {**vars(profile), "payload_per_frame": payload_per_frame(profile)}


def base_name(name: str) -> str:
    """Last path component of an uploaded name (browsers may send paths), with control
    characters replaced by ``_`` so that the name can be stored in a video (spec 11, S5)."""
    last = re.split(r"[\\/]", name.strip())[-1]
    last = "".join("_" if is_unsafe_name_char(char) else char for char in last).strip()
    return "file" if last in {"", ".", ".."} else last


def _output_name(chosen: str | None, default: str) -> str:
    return chosen.strip() if chosen and chosen.strip() else default


def _file_json(stored: StoredFile) -> dict[str, Any]:
    return dict(vars(stored))


def _job_json(job: Job) -> dict[str, Any]:
    """Job fields plus elapsed time, progress (0-1) and the estimated remaining seconds."""
    body = dict(vars(job))
    elapsed = None
    if job.started is not None:
        elapsed = (job.finished or time.time()) - job.started
    body["elapsed_seconds"] = elapsed
    body["progress"] = min(job.done, job.total) / job.total if job.total else None
    body["remaining_seconds"] = (
        None if elapsed is None else estimate_remaining(elapsed, job.done, job.total)
    )
    return body


def _error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


class _UploadGuard:
    """Refuses a bad upload before its body is read (spec 11, S2).

    The framework spools a request body to a temporary file before our handler runs, so the
    size has to be judged from the ``Content-Length`` header first. An upload without one
    (chunked) cannot be judged and is refused.
    """

    def __init__(self, app: ASGIApp, workspace: Workspace) -> None:
        self.app = app
        self.limit = workspace.max_upload_bytes + _MULTIPART_OVERHEAD
        self.max_upload_bytes = workspace.max_upload_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] == "POST" and scope["path"] == "/api/files":
            problem = self._problem(dict(scope["headers"]).get(b"content-length"))
            if problem is not None:
                await _error(*problem)(scope, receive, send)
                return
        await self.app(scope, receive, send)

    def _problem(self, length: bytes | None) -> tuple[int, str] | None:
        if length is None:
            return 411, "an upload needs a Content-Length header (chunked uploads are not accepted)"
        if not length.isdigit():
            return 400, "invalid Content-Length header"
        if int(length) > self.limit:
            return 413, f"file is larger than the limit of {self.max_upload_bytes} bytes"
        return None


# --- app -----------------------------------------------------------------------------------


def create_app(
    workspace: Workspace,
    runner: JobRunner,
    transcoder: VideoTranscoder | None = None,
    check_interval: float = _CHECK_INTERVAL,
) -> FastAPI:
    service = transcoder or VideoTranscoder()
    app = FastAPI(title="vidstore", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.workspace_root = str(workspace.root)
    app.add_middleware(_UploadGuard, workspace=workspace)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.exception_handler(UnknownFileError)
    def _unknown(request: Request, error: UnknownFileError) -> JSONResponse:
        return _error(404, str(error))

    @app.exception_handler(TooLargeError)
    def _too_large(request: Request, error: TooLargeError) -> JSONResponse:
        return _error(413, str(error))

    @app.exception_handler(JobAlreadyFinishedError)
    def _already_finished(request: Request, error: JobAlreadyFinishedError) -> JSONResponse:
        return _error(409, str(error))

    @app.exception_handler(QueueFullError)
    def _queue_full(request: Request, error: QueueFullError) -> JSONResponse:
        return _error(429, str(error))

    @app.exception_handler(VidstoreError)
    def _expected(request: Request, error: VidstoreError) -> JSONResponse:
        return _error(400, str(error))

    @app.exception_handler(RequestValidationError)
    def _invalid(request: Request, error: RequestValidationError) -> JSONResponse:
        problems = [
            f"{'.'.join(str(part) for part in item['loc'][1:]) or 'body'}: {item['msg']}"
            for item in error.errors()
        ]
        return _error(400, "; ".join(problems) or "invalid request")

    @app.exception_handler(HTTPException)
    def _http(request: Request, error: HTTPException) -> JSONResponse:
        return _error(error.status_code, str(error.detail))

    @app.exception_handler(Exception)
    def _crash(request: Request, error: Exception) -> JSONResponse:
        _log.exception("request failed")
        return _error(500, "internal error")

    @app.get("/", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(STATIC / "index.html", media_type="text/html")

    @app.get("/api/presets")
    def presets() -> dict[str, Any]:
        limits: dict[str, Any] = {k: {"min": lo, "max": hi} for k, (lo, hi) in LIMITS.items()}
        limits["strength"] = {"min": STRENGTH_MIN, "max": STRENGTH_MAX, "default": DEFAULT_STRENGTH}
        return {
            "default": DEFAULT_PRESET,
            "presets": [{"name": n, **_profile_json(p)} for n, p in PRESETS.items()],
            "limits": limits,
            "max_upload_bytes": workspace.max_upload_bytes,
            "max_total_bytes": workspace.max_total_bytes,
            "max_disk_bytes": workspace.max_disk_bytes,
            "min_free_bytes": workspace.min_free_bytes,
        }

    @app.get("/api/files")
    def list_files() -> list[dict[str, Any]]:
        return [_file_json(f) for f in workspace.list()]

    @app.post("/api/files", status_code=201)
    def upload(file: Annotated[UploadFile | None, File()] = None) -> Any:
        if file is None:
            raise InvalidParameterError("no file in the upload (form field 'file')")
        stored = workspace.add_upload(file.filename or "", file.file)
        return _file_json(stored)

    @app.get("/api/files/{file_id}")
    def download(file_id: str) -> FileResponse:
        stored = workspace.get(file_id)
        media = "video/mp4" if stored.kind == "video" else "application/octet-stream"
        return FileResponse(workspace.path(file_id), filename=stored.name, media_type=media)

    @app.delete("/api/files/{file_id}", status_code=204)
    def delete(file_id: str) -> Response:
        workspace.delete(file_id)
        return Response(status_code=204)

    @app.post("/api/info")
    def info(body: InfoRequest) -> dict[str, Any]:
        stored = workspace.get(body.file_id)
        profile = _profile(body, body.carrier)
        estimate = plan(profile, stored.size)
        return {**vars(estimate), "profile": _profile_json(profile), "file_size": stored.size}

    @app.get("/api/jobs")
    def list_jobs() -> list[dict[str, Any]]:
        return [_job_json(j) for j in runner.list()]

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> dict[str, Any]:
        try:
            return _job_json(runner.get(job_id))
        except KeyError:
            raise HTTPException(404, f"no such job: {job_id}") from None

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel_job(job_id: str) -> dict[str, Any]:
        try:
            return _job_json(runner.cancel(job_id))
        except KeyError:
            raise HTTPException(404, f"no such job: {job_id}") from None

    @app.post("/api/jobs", status_code=202)
    def start_job(body: JobRequest) -> dict[str, Any]:
        if isinstance(body, EncodeRequest):
            job = _submit_encode(body)
        elif isinstance(body, DecodeRequest):
            job = _submit_decode(body)
        else:
            job = _submit_verify(body)
        return _job_json(job)

    def _submit_encode(body: EncodeRequest) -> Job:
        source = workspace.get(body.file_id)
        if body.carrier_id is None and body.strength is not None:
            raise InvalidParameterError("strength works only with a carrier film")
        strength = DEFAULT_STRENGTH if body.strength is None else body.strength
        if body.carrier_id is not None:
            workspace.get(body.carrier_id)
            check_strength(strength)
        profile = _profile(body, body.carrier_id is not None)
        stored_name = base_name(source.name)
        output = _output_name(body.output_name, f"{stored_name}.mp4")

        def work(report: Report) -> JobOutcome:
            carrier = None
            if body.carrier_id is not None:
                carrier = Carrier(workspace.path(body.carrier_id), strength)
            source_path = workspace.path(body.file_id)
            return _into_result(
                output,
                lambda target: service.encode(
                    source_path,
                    target,
                    profile,
                    body.verify,
                    carrier,
                    stored_name=stored_name,
                    progress=guarded(report),
                ),
            )

        return runner.submit_with_progress("encode", source.name, work)

    def _submit_decode(body: DecodeRequest) -> Job:
        video = workspace.get(body.file_id)

        def work(report: Report) -> JobOutcome:
            names: list[str] = []
            video_path = workspace.path(body.file_id)
            # the transcoder's temporary file is named after the video, not after the result
            leftover = workspace.root / f".{video_path.name}.vidstore.part"

            def restore(target: Path) -> None:
                names.append(service.decode_to(video_path, target, progress=guarded(report)).name)

            try:
                return _into_result(lambda: _output_name(body.output_name, names[0]), restore)
            finally:
                leftover.unlink(missing_ok=True)

        return runner.submit_with_progress("decode", video.name, work)

    def _submit_verify(body: VerifyRequest) -> Job:
        source = workspace.get(body.file_id)
        video = workspace.get(body.video_id)

        def work(report: Report) -> JobOutcome:
            file_path, video_path = workspace.path(body.file_id), workspace.path(body.video_id)
            return JobOutcome(matches=service.verify(file_path, video_path, progress=report))

        return runner.submit_with_progress("verify", f"{source.name} / {video.name}", work)

    def guarded(report: Report) -> Report:
        """Report progress and, every ``check_interval`` seconds, check the workspace limits.

        A job that would fill the workspace or the disk ends with ``TooLargeError``.
        """
        last = float("-inf")

        def check_and_report(phase: str, done: int, total: int | None) -> None:
            nonlocal last
            now = time.monotonic()
            if now - last >= check_interval:
                last = now
                workspace.check_room()
            report(phase, done, total)

        return check_and_report

    def _into_result(name: str | Callable[[], str], produce: Callable[[Path], None]) -> JobOutcome:
        """Run ``produce`` into a fresh result path; register it on success, discard otherwise."""
        result_id, target = workspace.new_result_path()
        try:
            produce(target)
            workspace.check_room()  # the last frames may have pushed it over the limit
            workspace.register_result(result_id, name if isinstance(name, str) else name())
        except BaseException:
            workspace.discard(result_id)
            raise
        return JobOutcome(result_id=result_id)

    return app


def _check_address(host: str, port: int) -> None:
    """Raise ``OSError`` if the server could not listen on ``host:port``.

    uvicorn would only log such a failure and exit with code 3; checking first gives the
    caller a real error (spec 11, S6). The probe socket is closed again at once.
    """
    family, kind, protocol, _, address = socket.getaddrinfo(
        host, port, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE
    )[0]
    with socket.socket(family, kind, protocol) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # as uvicorn does
        probe.bind(address)


def serve(
    host: str = "127.0.0.1",
    port: int = 3000,
    max_upload_mb: int = 1024,
    max_workspace_mb: int = 2048,
    max_disk_mb: int = 8192,
    run: Callable[..., None] | None = None,
) -> None:
    """Run the web UI until it is stopped; the temporary workspace is removed afterwards.

    ``max_disk_mb`` limits all files together (uploads and results). ``run`` is for tests; by
    default the address is checked first and uvicorn runs the app.
    """
    if max_disk_mb < max_workspace_mb:
        raise InvalidParameterError(
            f"the disk limit ({max_disk_mb} MB) must not be smaller than the upload limit "
            f"({max_workspace_mb} MB)"
        )
    if run is None:
        _check_address(host, port)  # before anything is created or printed
        run = uvicorn.run
    with Workspace(
        max_upload_mb * 1024 * 1024,
        max_workspace_mb * 1024 * 1024,
        max_disk_bytes=max_disk_mb * 1024 * 1024,
        min_free_bytes=_MIN_FREE_BYTES,
    ) as workspace:
        runner = JobRunner()
        try:
            print(f"vidstore web UI: http://{host}:{port}  (stop with Ctrl+C)", flush=True)
            print(f"temporary files: {workspace.root} (removed when the server stops)", flush=True)
            run(create_app(workspace, runner), host=host, port=port, log_level="warning")
        finally:
            runner.stop()
