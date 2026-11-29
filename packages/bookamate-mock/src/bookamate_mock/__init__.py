"""Local mock of the bookamat API (ADR 0002). Not published."""

from bookamate_mock.app import create_app
from bookamate_mock.server import MockServer

__all__ = ["MockServer", "create_app"]
