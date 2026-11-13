"""Typer entry point."""

import typer

from vidstore.domain.greeting import greeting

app = typer.Typer(help="vidstore: store any file as an mp4 video and restore it.")


@app.callback()
def main() -> None:
    """vidstore command line."""


@app.command()
def hello(name: str = typer.Argument("world", help="Who to greet.")) -> None:
    """Print a greeting (walking skeleton)."""
    typer.echo(greeting(name))


if __name__ == "__main__":
    app()
