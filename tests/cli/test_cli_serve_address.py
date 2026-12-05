"""Spec 11 S6: `serve` reports an unusable address as one clear line, with the real uvicorn."""

import errno
import socket
from collections.abc import Iterator

import pytest
from typer.testing import CliRunner

from vidstore.cli.app import app
from vidstore.web.server import _check_address

runner = CliRunner()


@pytest.fixture
def busy_port() -> Iterator[int]:
    """A port on which something really listens."""
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        yield int(listener.getsockname()[1])


def test_serve_with_a_busy_port_fails_with_one_clear_line(busy_port: int) -> None:
    result = runner.invoke(app, ["serve", "--port", str(busy_port)])
    assert result.exit_code == 1
    # no banner ("vidstore web UI: ..."), no uvicorn log line: only our message
    assert result.output.strip() == "Error: Address already in use"


def test_serve_with_an_unusable_host_fails_with_one_clear_line() -> None:
    result = runner.invoke(app, ["serve", "--host", "999.1.1.1"])
    assert result.exit_code == 1
    assert result.output.startswith("Error: ")
    assert len(result.output.strip().splitlines()) == 1
    assert "Traceback" not in result.output


def test_check_address_accepts_a_free_address_and_rejects_a_busy_one(busy_port: int) -> None:
    _check_address("127.0.0.1", 0)  # port 0: the system picks a free one
    with pytest.raises(OSError) as raised:
        _check_address("127.0.0.1", busy_port)
    assert raised.value.errno == errno.EADDRINUSE


def test_check_address_does_not_keep_the_port_occupied() -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = int(probe.getsockname()[1])
    _check_address("127.0.0.1", port)
    _check_address("127.0.0.1", port)  # a second call works: nothing was left bound
    with socket.socket() as again:
        again.bind(("127.0.0.1", port))
