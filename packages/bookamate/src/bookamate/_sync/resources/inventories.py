# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Inventories (upstream ``inventories.txt``) and their tag assignments (``tags_inventories.txt``).

Never cached by the client: every call sends a request.
"""

from collections.abc import Sequence
from typing import Unpack

from bookamate._query import query
from bookamate._sync._pagination import Page
from bookamate._sync._resource import ReadableResource
from bookamate._sync._transport import Transport
from bookamate._web import AccountPages, ItemPage, ListPage
from bookamate.models import (
    Inventory,
    InventoryFilters,
    InventoryOrdering,
    InventoryTag,
    InventoryTagOrdering,
)


class Inventories(ReadableResource[Inventory], ListPage, ItemPage):
    """The Account's inventories (Anlagen), assets written off over several years.

    In the web UI, ``web_url()`` is the list of current inventories and
    ``item_web_url(id)`` an inventory's edit page (docs/bookamat-api/web-ui.md).
    """

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(transport, f"{pages.country}/{pages.year}/inventories/", Inventory)
        ListPage.__init__(self, pages, "anlagen/aktuell/")
        ItemPage.__init__(self, pages, "anlage/{id}/editieren/")

    def list(
        self,
        *,
        ordering: Sequence[InventoryOrdering] | None = None,
        limit: int | None = None,
        page: int | None = None,
        **filters: Unpack[InventoryFilters],
    ) -> Page[Inventory]:
        """Return a page of the inventories.

        Args:
            ordering: Fields to order by, ascending, the first first.
            limit: Items per page, from 1 to 100; bookamat's default is 10.
            page: The page to return, counted from 1 (default 1).
            **filters: The filters to apply (``InventoryFilters``).

        Raises:
            ValueError: If ``limit`` or ``page`` is out of range; nothing is sent.
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        return self._list(query(filters, ordering), limit=limit, page=page)


class InventoryTags(ReadableResource[InventoryTag]):
    """The tags assigned to the Account's inventories (Anlagentags)."""

    def __init__(self, transport: Transport, pages: AccountPages) -> None:
        super().__init__(transport, f"{pages.country}/{pages.year}/inventories/tags/", InventoryTag)

    def list(
        self,
        *,
        inventory: int | None = None,
        tag: int | None = None,
        ordering: Sequence[InventoryTagOrdering] | None = None,
        limit: int | None = None,
        page: int | None = None,
    ) -> Page[InventoryTag]:
        """Return a page of the tag assignments.

        Args:
            inventory: Only those of this inventory's id.
            tag: Only those of this tag's id.
            ordering: Fields to order by, ascending, the first first.
            limit: Items per page, from 1 to 100; bookamat's default is 10.
            page: The page to return, counted from 1 (default 1).

        Raises:
            ValueError: If ``limit`` or ``page`` is out of range; nothing is sent.
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        filters = {
            name: value
            for name, value in (("inventory", inventory), ("tag", tag))
            if value is not None
        }
        return self._list(query(filters, ordering), limit=limit, page=page)
