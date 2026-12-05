"""Pages of a list, and iteration over all of them (ADR 0009).

A page follows bookamat's own ``next`` and ``previous`` links (basics.txt,
"Pagination"), so the query of the first request (``limit``, filters) carries over
as bookamat continues it. The links' page number is their ``page`` parameter, or 1
without one (docs/bookamat-api/bookings.md, "Pagination").
"""

from collections.abc import AsyncIterator

import httpx

from bookamate._async._transport import Transport
from bookamate._errors import BookamatError, parse_response
from bookamate.models import ListResponse
from bookamate.models._base import Response

MAX_LIMIT = 100
"""The most results bookamat returns per page (basics.txt, "Pagination")."""


class AsyncPage[T: Response]:
    """One page of a list: the total, this page's items, and links to its neighbours.

    Iterating over the page yields its items, then those of every following page,
    fetching each page only when its first item is needed. Stopping early sends no
    further request.
    """

    def __init__(
        self,
        transport: Transport,
        model: type[ListResponse[T]],
        response: ListResponse[T],
        number: int,
    ) -> None:
        self._transport = transport
        self._model = model
        self.count = response.count
        """How many items the whole list has, across all pages."""
        self.next = response.next
        """bookamat's link to the next page, or ``None`` on the last one."""
        self.previous = response.previous
        """bookamat's link to the previous page, or ``None`` on the first one."""
        self.results = response.results
        """This page's items."""
        self.number = number
        """This page's number, counted from 1."""

    async def next_page(self) -> AsyncPage[T] | None:
        """Fetch the next page, or return ``None`` on the last one.

        Raises:
            BookamatError: As ``Transport.request()``; ``client:foreign_link`` if
                bookamat's link leaves the API root.
        """
        if self.next is None:
            return None
        return await fetch_link(self._transport, self._model, self.next)

    async def previous_page(self) -> AsyncPage[T] | None:
        """Fetch the previous page, or return ``None`` on the first one.

        Raises:
            BookamatError: As ``next_page()``.
        """
        if self.previous is None:
            return None
        return await fetch_link(self._transport, self._model, self.previous)

    async def __aiter__(self) -> AsyncIterator[T]:
        page: AsyncPage[T] | None = self
        while page is not None:
            for item in page.results:
                yield item
            page = await page.next_page()

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(number={self.number}, count={self.count},"
            f" results={len(self.results)})"
        )


async def fetch_page[T: Response](
    transport: Transport,
    model: type[ListResponse[T]],
    path: str,
    params: dict[str, str | int],
) -> AsyncPage[T]:
    """Fetch the page of ``path`` that ``params`` select (``page``, ``limit``, filters)."""
    response = await transport.get(path, params=params)
    return _page(transport, model, response, int(params.get("page", 1)))


async def fetch_link[T: Response](
    transport: Transport, model: type[ListResponse[T]], link: str
) -> AsyncPage[T]:
    """Fetch the page bookamat's ``link`` points to.

    Raises:
        BookamatError: ``client:invalid_link`` if the link's ``page`` isn't a number,
            before anything is sent; otherwise as ``Transport.get_link()``.
    """
    number = page_number(link)
    return _page(transport, model, await transport.get_link(link), number)


def _page[T: Response](
    transport: Transport, model: type[ListResponse[T]], response: httpx.Response, number: int
) -> AsyncPage[T]:
    return AsyncPage(transport, model, parse_response(model, response), number)


def page_number(link: str) -> int:
    """The page number of a list link: its ``page`` parameter, or 1 without one.

    Raises:
        BookamatError: ``client:invalid_link`` if ``page`` isn't a number.
    """
    page = httpx.URL(link).params.get("page", "1")
    if not page.isdigit():
        raise BookamatError("client:invalid_link", f"bookamat linked to page {page!r}: {link}")
    return int(page)


def check_paging(limit: int | None, page: int | None) -> None:
    """Raise ``ValueError`` for a ``limit`` or ``page`` bookamat doesn't take."""
    if limit is not None and not 1 <= limit <= MAX_LIMIT:
        raise ValueError(f"limit must be from 1 to {MAX_LIMIT}, not {limit}")
    if page is not None and page < 1:
        raise ValueError(f"page must be 1 or more, not {page}")
