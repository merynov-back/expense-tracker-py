import asyncio
import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest

from tests.conftest import TEST_DATABASE_URL, _reset_and_seed

STARTUP_TIMEOUT_SECONDS = 15


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
        return port


@pytest.fixture(scope="session")
def server_url(
    migrated_database: None, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[str]:
    """Real uvicorn in a subprocess on a free port, on the test database."""
    port = free_port()
    url = f"http://127.0.0.1:{port}"
    log_path: Path = tmp_path_factory.mktemp("uvicorn") / "server.log"
    with log_path.open("w") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            env={**os.environ, "DATABASE_URL": TEST_DATABASE_URL},
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
            while True:
                if process.poll() is not None:
                    pytest.fail(f"uvicorn exited:\n{log_path.read_text()}")
                try:
                    if httpx2.get(f"{url}/openapi.json").status_code == 200:
                        break
                except httpx2.TransportError:
                    pass
                if time.monotonic() > deadline:
                    pytest.fail(f"uvicorn did not start:\n{log_path.read_text()}")
                time.sleep(0.1)
            yield url
        finally:
            process.terminate()
            process.wait(timeout=10)


@pytest.fixture
def http(server_url: str) -> Iterator[httpx2.Client]:
    """HTTP client to the running server; database reset to test data."""
    asyncio.run(_reset_and_seed())
    with httpx2.Client(base_url=server_url) as client:
        yield client
