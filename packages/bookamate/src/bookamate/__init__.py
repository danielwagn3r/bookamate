"""Unofficial typed client for the bookamat API."""

from bookamate._async.client import AsyncClient
from bookamate._sync.client import Client

__all__ = ["AsyncClient", "Client"]
