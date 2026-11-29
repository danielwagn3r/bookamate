"""Run the mock on a local port in a background thread, for tests."""

import socket
import threading
import time
from types import TracebackType
from typing import Self

import uvicorn

from bookamate_mock.app import API_PREFIX, MockState, create_app


class MockServer:
    """A running mock on ``127.0.0.1`` and a free port.

    Use it as a context manager; ``base_url`` is what the client takes as its
    ``base_url`` (or ``BOOKAMATE_BASE_URL``).
    """

    def __init__(self) -> None:
        self.app = create_app()
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.bind(("127.0.0.1", 0))
        host, port = self._socket.getsockname()
        self.base_url = f"http://{host}:{port}{API_PREFIX}/"
        config = uvicorn.Config(self.app, log_level="warning", lifespan="off")
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(
            target=self._server.run, kwargs={"sockets": [self._socket]}, daemon=True
        )

    @property
    def state(self) -> MockState:
        """The in-memory state of the mocked resources."""
        state: MockState = self.app.state.mock
        return state

    def start(self, timeout: float = 10.0) -> None:
        """Start serving and wait until the server accepts connections."""
        self._thread.start()
        deadline = time.monotonic() + timeout
        while not self._server.started:
            if not self._thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("bookamate-mock did not start")
            time.sleep(0.01)

    def stop(self) -> None:
        """Stop serving and release the port."""
        self._server.should_exit = True
        self._thread.join(timeout=10)
        self._socket.close()

    def __enter__(self) -> Self:
        self.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.stop()
