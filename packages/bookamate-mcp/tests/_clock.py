"""A test clock for the configuration cache."""


class FakeClock:
    """A monotonic clock that moves only when a test moves it, in seconds."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now
