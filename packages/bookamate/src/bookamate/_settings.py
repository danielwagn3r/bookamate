"""Settings shared by the async and sync clients (ADR 0009).

Values come from arguments first, then ``BOOKAMATE_*`` environment variables, then
defaults. The code never reads a ``.env`` file: tools such as ``uv run --env-file``
load one into the environment, so the caller decides which file counts.
"""

from pydantic import PositiveFloat, PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_BASE_URL = "https://www.bookamat.com/api/v1/"
"""The API root. Resource URLs add ``<country>/<year>/`` and the resource path."""

ENV_PREFIX = "BOOKAMATE_"


class BookamateSettings(BaseSettings):
    """Everything a client is configured with, each also a ``BOOKAMATE_*`` variable."""

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX, env_file=None, env_ignore_empty=True, extra="ignore"
    )

    username: str | None = None
    """The bookamat username (``BOOKAMATE_USERNAME``)."""
    api_key: SecretStr | None = None
    """The user's personal API key, found under "Mein Account" (``BOOKAMATE_API_KEY``)."""
    base_url: str = DEFAULT_BASE_URL
    """The API root (``BOOKAMATE_BASE_URL``); point it at ``bookamate-mock`` in tests."""
    subdomain: str | None = None
    """The user's Subdomain, ``<subdomain>.bookamat.com`` (``BOOKAMATE_SUBDOMAIN``).
    The API doesn't use it; only web addresses need it."""
    retry_attempts: PositiveInt = 3
    """Attempts per request, the first included (``BOOKAMATE_RETRY_ATTEMPTS``; ADR 0010)."""
    retry_timeout: PositiveFloat = 30.0
    """Seconds all attempts of one request may take (``BOOKAMATE_RETRY_TIMEOUT``)."""
    connect_timeout: PositiveFloat = 5.0
    """Seconds to wait for a connection (``BOOKAMATE_CONNECT_TIMEOUT``)."""
    read_timeout: PositiveFloat = 30.0
    """Seconds to wait for an answer (``BOOKAMATE_READ_TIMEOUT``)."""


def env_name(field: str) -> str:
    """The environment variable of a settings field, e.g. ``BOOKAMATE_API_KEY``."""
    return f"{ENV_PREFIX}{field.upper()}"
