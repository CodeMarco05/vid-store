"""Typer entry point: commands, options and help. Spec: docs/specs/03-cli.md"""

import functools
from collections.abc import Callable
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Annotated

import typer

from vidstore.domain.capacity import check_usable, payload_per_frame, plan
from vidstore.domain.errors import InputError, VidstoreError
from vidstore.domain.profiles import (
    DEFAULT_PRESET,
    DEFAULT_STRENGTH,
    PRESETS,
    STRENGTH_MAX,
    STRENGTH_MIN,
    Profile,
    check_strength,
    parse_resolution,
    resolve_profile,
)
from vidstore.domain.records import is_unsafe_name_char
from vidstore.service.pipeline import (
    Carrier,
    Transcoder,
    check_decode_paths,
    check_encode_paths,
    check_verify_paths,
)
from vidstore.service.transcoder import VideoTranscoder

app = typer.Typer(
    help="Store any file as an mp4 video of pixel grids and restore it bit-exactly.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_show_locals=False,  # unexpected errors must not print variable values
)

PRESET_HELP = f"Preset: {', '.join(PRESETS)}. Default: {DEFAULT_PRESET}. Other options override it."
PresetOption = Annotated[str, typer.Option("--preset", help=PRESET_HELP)]
ColorOption = Annotated[
    int | None,
    typer.Option("--color", help="Bits per cell, 1-3 (1 black/white, 2 gray, 3 colour)."),
]
CellOption = Annotated[
    int | None, typer.Option("--cell-size", help="Cell edge in pixels, 4-64. Larger = more robust.")
]
ResolutionOption = Annotated[
    str | None,
    typer.Option("--resolution", help="Video size as WxH (even numbers), e.g. 1920x1080."),
]
FpsOption = Annotated[int | None, typer.Option("--fps", help="Frames per second, 1-60.")]
RepeatOption = Annotated[
    int | None, typer.Option("--repeat", help="Show every frame this many times, 1-10.")
]
FecOption = Annotated[
    int | None,
    typer.Option("--fec", help="Reed-Solomon parity bytes per block, 2-254. More = more robust."),
]

CarrierOption = Annotated[
    Path | None,
    typer.Option(
        "--carrier",
        metavar="FILM",
        help="Draw the data onto this film (looks like the film; 1 or 3 bits; about half the "
        "capacity).",
    ),
]
StrengthOption = Annotated[
    int | None,
    typer.Option(
        "--strength",
        help=f"Carrier strength, {STRENGTH_MIN}-{STRENGTH_MAX} (default {DEFAULT_STRENGTH}). "
        "More = more robust, less like the film. Only with --carrier.",
    ),
]


def _shown(text: str) -> str:
    """Text for the terminal: control characters appear as escapes (``\\x1b``), not raw."""
    return "".join(repr(char)[1:-1] if is_unsafe_name_char(char) else char for char in text)


def _os_error_message(error: OSError) -> str:
    """``No space left on device: /path`` (reason first, path if the error names one)."""
    reason = _shown(error.strerror or str(error))
    if not error.filename:
        return reason
    path = _shown(str(error.filename))
    if error.filename2:  # rename and replace errors name a source and a destination
        path += f" -> {_shown(str(error.filename2))}"
    return f"{reason}: {path}"


def _handled[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    """Turn expected errors into a short message and exit code 1 (never a traceback).

    Expected: our own errors and operating system errors (rights, full disk, port in use).
    Programming errors are not caught on purpose.
    """

    @functools.wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return function(*args, **kwargs)
        except VidstoreError as error:
            typer.echo(f"Error: {error}", err=True)
            raise typer.Exit(1) from None
        except OSError as error:
            typer.echo(f"Error: {_os_error_message(error)}", err=True)
            raise typer.Exit(1) from None

    return wrapper


def _transcoder(context: typer.Context) -> Transcoder:
    backend: Transcoder | None = context.obj
    return backend if backend is not None else VideoTranscoder()


def _profile(
    preset: str,
    color: int | None,
    cell_size: int | None,
    resolution: str | None,
    fps: int | None,
    repeat: int | None,
    fec: int | None,
    carrier: bool = False,
) -> Profile:
    width, height = parse_resolution(resolution) if resolution else (None, None)
    profile = resolve_profile(
        preset,
        color_bits=color,
        cell_size=cell_size,
        width=width,
        height=height,
        fps=fps,
        repeat=repeat,
        nsym=fec,
        carrier=carrier or None,
    )
    check_usable(profile)
    return profile


def _describe(profile: Profile) -> str:
    return (
        f"{profile.width}x{profile.height}, {profile.color_bits} bit/cell, "
        f"cell {profile.cell_size}px, {profile.fps} fps, repeat {profile.repeat}, "
        f"fec {profile.nsym}" + (", carrier film (cell pairs)" if profile.carrier else "")
    )


def _version(show: bool) -> None:
    if show:
        typer.echo(f"vidstore {package_version('vidstore')}")
        raise typer.Exit


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option("--version", callback=_version, is_eager=True, help="Show the version."),
    ] = False,
) -> None:
    """vidstore command line."""


@app.command(epilog="Example:  vidstore encode archive.zip archive.mp4 --preset youtube")
@_handled
def encode(
    context: typer.Context,
    source: Annotated[Path, typer.Argument(metavar="INPUT", help="File to store.")],
    target: Annotated[Path, typer.Argument(metavar="OUTPUT", help="Video to create (.mp4).")],
    preset: PresetOption = DEFAULT_PRESET,
    color: ColorOption = None,
    cell_size: CellOption = None,
    resolution: ResolutionOption = None,
    fps: FpsOption = None,
    repeat: RepeatOption = None,
    fec: FecOption = None,
    carrier: CarrierOption = None,
    strength: StrengthOption = None,
    force: Annotated[bool, typer.Option("--force", help="Overwrite an existing OUTPUT.")] = False,
    no_verify: Annotated[
        bool, typer.Option("--no-verify", help="Skip decoding the result to check it.")
    ] = False,
) -> None:
    """Turn a file into an mp4 video (the video is checked by decoding it again)."""
    if strength is not None and carrier is None:
        raise InputError("--strength works only with --carrier")
    film = None
    if carrier is not None:
        film = Carrier(carrier, DEFAULT_STRENGTH if strength is None else strength)
        check_strength(film.strength)
    profile = _profile(preset, color, cell_size, resolution, fps, repeat, fec, film is not None)
    check_encode_paths(source, target, force, carrier)
    size = source.stat().st_size
    estimate = plan(profile, size)
    typer.echo(
        f"Encoding {source.name} ({size} bytes) -> {target.name}: "
        f"{estimate.data_frames} data frames, {estimate.video_frames} video frames, "
        f"about {estimate.duration_seconds:.1f} s"
    )
    _transcoder(context).encode(source, target, profile, not no_verify, carrier=film)
    typer.echo(f"Done: {target}")


@app.command(epilog="Example:  vidstore decode archive.mp4 archive.zip")
@_handled
def decode(
    context: typer.Context,
    video: Annotated[Path, typer.Argument(metavar="VIDEO", help="Video made by vidstore.")],
    target: Annotated[
        Path | None,
        typer.Argument(metavar="OUTPUT", help="File to restore. Default: the stored file name."),
    ] = None,
    force: Annotated[bool, typer.Option("--force", help="Overwrite an existing OUTPUT.")] = False,
) -> None:
    """Restore the original file from a video."""
    check_decode_paths(video, target, force)
    restored = _transcoder(context).decode(video, target)
    typer.echo(f"Restored: {restored}")


@app.command(epilog="Example:  vidstore verify archive.zip archive.mp4")
@_handled
def verify(
    context: typer.Context,
    source: Annotated[Path, typer.Argument(metavar="FILE", help="The original file.")],
    video: Annotated[Path, typer.Argument(metavar="VIDEO", help="Video to compare against.")],
) -> None:
    """Check whether a video contains exactly this file (writes nothing)."""
    check_verify_paths(source, video)
    if _transcoder(context).verify(source, video):
        typer.echo("The video matches the file.")
    else:
        raise InputError("the video does not contain this file")


@app.command(epilog="Example:  vidstore info archive.zip --preset youtube")
@_handled
def info(
    source: Annotated[Path, typer.Argument(metavar="FILE", help="File to calculate for.")],
    preset: PresetOption = DEFAULT_PRESET,
    color: ColorOption = None,
    cell_size: CellOption = None,
    resolution: ResolutionOption = None,
    fps: FpsOption = None,
    repeat: RepeatOption = None,
    fec: FecOption = None,
    carrier: CarrierOption = None,
) -> None:
    """Show how big the video for a file would be (estimate, nothing is written)."""
    profile = _profile(preset, color, cell_size, resolution, fps, repeat, fec, carrier is not None)
    if not source.exists():
        raise InputError(f"file not found: {source}")
    if not source.is_file():
        raise InputError(f"not a file: {source}")
    size = source.stat().st_size
    estimate = plan(profile, size)
    typer.echo(f"File: {source.name} ({size} bytes)")
    typer.echo(f"Profile: {_describe(profile)}")
    typer.echo(f"Payload per frame: {estimate.payload_per_frame} bytes")
    typer.echo(
        f"Data frames: {estimate.data_frames} "
        f"(+ {estimate.boot_frames} boot, {estimate.meta_frames} meta)"
    )
    typer.echo(f"Video frames: {estimate.video_frames} (repeat {profile.repeat})")
    typer.echo(f"Duration: {estimate.duration_seconds:.1f} s")


@app.command(epilog="Example:  vidstore serve --port 8080")
@_handled
def serve(
    host: Annotated[
        str, typer.Option("--host", help="Address to listen on. Only this computer by default.")
    ] = "127.0.0.1",
    port: Annotated[int, typer.Option("--port", min=1, max=65535, help="Port, 1-65535.")] = 3000,
    max_upload_mb: Annotated[
        int, typer.Option("--max-upload-mb", min=1, help="Largest upload in MB.")
    ] = 1024,
    max_workspace_mb: Annotated[
        int, typer.Option("--max-workspace-mb", min=1, help="All uploads together, in MB.")
    ] = 2048,
    max_disk_mb: Annotated[
        int,
        typer.Option(
            "--max-disk-mb",
            min=1,
            help="All files together, uploads and results, in MB. Not below --max-workspace-mb.",
        ),
    ] = 8192,
) -> None:
    """Start the local web UI (files live in a temporary folder until it stops)."""
    from vidstore.web import server  # imported here: the other commands do not need the web stack

    server.serve(
        host=host,
        port=port,
        max_upload_mb=max_upload_mb,
        max_workspace_mb=max_workspace_mb,
        max_disk_mb=max_disk_mb,
    )


@app.command()
def presets() -> None:
    """List the presets with their values and the payload per frame."""
    typer.echo(
        f"{'preset':<10} {'size':<10} {'bits':>4} {'cell':>4} {'fps':>3} {'rep':>3} "
        f"{'fec':>3} {'payload/frame':>14}"
    )
    for name, profile in PRESETS.items():
        typer.echo(
            f"{name:<10} {f'{profile.width}x{profile.height}':<10} {profile.color_bits:>4} "
            f"{profile.cell_size:>4} {profile.fps:>3} {profile.repeat:>3} {profile.nsym:>3} "
            f"{payload_per_frame(profile):>11} B"
        )
    typer.echo(f"\nDefault: {DEFAULT_PRESET}")


if __name__ == "__main__":
    app()
