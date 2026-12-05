"""Unofficial typed client for the bookamat API.

Models live in ``bookamate.models``.
"""

from bookamate._async._pagination import AsyncPage
from bookamate._async.client import AsyncAccountClient, AsyncClient
from bookamate._errors import BookamatError
from bookamate._settings import BookamateSettings
from bookamate._sync._pagination import Page
from bookamate._sync.client import AccountClient, Client

__all__ = [
    "AccountClient",
    "AsyncAccountClient",
    "AsyncClient",
    "AsyncPage",
    "BookamatError",
    "BookamateSettings",
    "Client",
    "Page",
]
