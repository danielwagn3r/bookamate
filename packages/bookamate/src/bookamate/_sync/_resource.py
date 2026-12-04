# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""The generic resource base: every resource is a declaration on it (ADR 0009).

A declaration names its path, relative to the API root (including the Account's
``<country>/<year>/`` prefix where it has one), and its model; the operations are
implemented here once.
"""

from bookamate._sync._transport import Transport
from bookamate.models import ListResponse
from bookamate.models._base import Response


class ReadableResource[T: Response]:
    """A resource that can be listed and read by id."""

    def __init__(self, transport: Transport, path: str, model: type[T]) -> None:
        self._transport = transport
        self._path = path
        self._model = model
        # Parametrized at runtime, so pydantic validates the items as ``model``.
        self._list_model = ListResponse[model]

    def list(self) -> ListResponse[T]:
        """Return the first page of the list.

        Raises:
            BookamatError: If bookamat answers with an error status (``api:<status>``).
        """
        response = self._transport.get(self._path)
        return self._list_model.model_validate_json(response.content)

    def get(self, id: int) -> T:
        """Return the item with ``id``.

        Raises:
            BookamatError: If bookamat answers with an error status, e.g. ``api:404``
                for an id that doesn't exist.
        """
        response = self._transport.get(f"{self._path}{id}/")
        return self._model.model_validate_json(response.content)
