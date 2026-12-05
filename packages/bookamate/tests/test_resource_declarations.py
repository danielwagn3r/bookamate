"""Every resource is declared as ADR 0009 and ADR 0013 describe.

- ADR 0009, "one module per resource": a subclass of ``ReadableResource`` in a module
  under ``bookamate._async.resources`` (or its generated ``_sync`` twin).
- ADR 0013: where docs/bookamat-api/web-ui.md, "Pages of a resource", records a list
  page (an item page), the resource offers ``web_url()`` (``item_web_url(id)``)
  pointing at it. The test reads the table, so a new row needs no change here.
"""

import re
from pathlib import Path

import pytest

from bookamate import AsyncClient, Client
from bookamate._async._resource import ReadableResource as AsyncReadableResource
from bookamate._sync._resource import ReadableResource

WEB_UI = Path(__file__).parents[3] / "docs" / "bookamat-api" / "web-ui.md"

# Rows whose upstream page isn't the resource's attribute name. ``None``: the row
# has no resource of its own (another list of one, e.g. open bookings).
ATTRIBUTE_OF_ROW = {
    "Settings": "settings",
    "Inventory attachments": "inventory_attachments",
    "Booking attachments": "booking_attachments",
    "Open bookings": None,
    "Deleted bookings": None,
}


def resources(client: AsyncClient | Client) -> dict[str, object]:
    """Every resource on the client and on an Account view, by attribute name."""
    found: dict[str, object] = {}
    for holder in (client, client.account("at", 2026)):
        for name, value in vars(holder).items():
            if isinstance(value, AsyncReadableResource | ReadableResource):
                assert name not in found, f"{name} is on both the client and the Account view"
                found[name] = value
    return found


def pages() -> dict[str, tuple[str | None, str | None]]:
    """The recorded list page and item page of each resource in web-ui.md, by attribute."""
    text = WEB_UI.read_text()
    table = text.split("## Pages of a resource", 1)[1].split("\n## ", 1)[0]
    found: dict[str, tuple[str | None, str | None]] = {}
    for line in table.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        match = re.fullmatch(r"(.+?) \(`(\w+)`\)", cells[0]) if len(cells) == 4 else None
        if match is None:
            continue  # header, separator, prose
        label, page = match.groups()
        attribute = ATTRIBUTE_OF_ROW.get(label, page)
        if attribute is not None:
            # A new row on a page another row names needs its entry in ATTRIBUTE_OF_ROW.
            assert attribute not in found, f"two rows of web-ui.md map to {attribute}: {label}"
            found[attribute] = (first_path(cells[2]), first_path(cells[3]))
    return found


def first_path(cell: str) -> str | None:
    """The first path in backticks, or None for "none" and "not recorded"."""
    match = re.search(r"`([^`]+)`", cell)
    return match.group(1) if match else None


@pytest.fixture(params=[AsyncClient, Client])
def client(request: pytest.FixtureRequest) -> AsyncClient | Client:
    variant: type[AsyncClient | Client] = request.param
    return variant(username="dev", api_key="dummy", subdomain="example")


def test_the_table_is_read() -> None:
    # Guards the parser: a changed table layout would otherwise check nothing.
    assert pages()["bookings"] == ("buchungen/alle-monate/", "buchung/{id}/editieren/")
    assert pages()["settings"] == ("einstellungen/grundeinstellungen/", None)


def test_every_resource_has_its_own_class_in_a_resource_module(
    client: AsyncClient | Client,
) -> None:
    variant = "_async" if isinstance(client, AsyncClient) else "_sync"

    misplaced = {
        name: f"{type(resource).__module__}.{type(resource).__qualname__}"
        for name, resource in resources(client).items()
        if type(resource) in (AsyncReadableResource, ReadableResource)
        or not type(resource).__module__.startswith(f"bookamate.{variant}.resources.")
    }
    assert misplaced == {}


def test_a_resource_with_a_recorded_page_links_to_it(client: AsyncClient | Client) -> None:
    root = "https://example.bookamat.com/at/2026/"
    built = resources(client)

    wrong: dict[str, str] = {}
    for name, (list_page, item_page) in pages().items():
        resource = built.get(name)
        if resource is None:
            continue  # not built yet
        if list_page is not None:
            web_url = getattr(resource, "web_url", None)
            if web_url is None or web_url() != root + list_page:
                wrong[name] = f"web_url() should be {root + list_page}"
        if item_page is not None:
            item_web_url = getattr(resource, "item_web_url", None)
            expected = root + item_page.format(id=7)
            if item_web_url is None or item_web_url(7) != expected:
                wrong[f"{name} item"] = f"item_web_url(7) should be {expected}"
    assert wrong == {}
