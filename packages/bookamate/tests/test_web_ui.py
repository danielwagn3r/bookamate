"""Links into the web UI, under the user's Subdomain (docs/bookamat-api/web-ui.md)."""

import pytest

from bookamate import AsyncClient, Client

VARIANTS = [AsyncClient, Client]


@pytest.mark.parametrize("client_class", VARIANTS)
def test_an_account_links_to_its_dashboard(client_class: type[AsyncClient | Client]) -> None:
    client = client_class(username="dev", api_key="dummy", subdomain="Example")

    assert client.account("AT", 2026).web_url() == "https://example.bookamat.com/at/2026/dashboard/"


@pytest.mark.parametrize("client_class", VARIANTS)
def test_settings_link_to_the_grundeinstellungen(
    client_class: type[AsyncClient | Client],
) -> None:
    client = client_class(username="dev", api_key="dummy", subdomain="example")

    assert (
        client.account("at", 2025).settings.web_url()
        == "https://example.bookamat.com/at/2025/einstellungen/grundeinstellungen/"
    )


@pytest.mark.parametrize("client_class", VARIANTS)
def test_a_link_needs_a_subdomain(client_class: type[AsyncClient | Client]) -> None:
    account = client_class(username="dev", api_key="dummy").account("at", 2026)

    with pytest.raises(RuntimeError, match="BOOKAMATE_SUBDOMAIN"):
        account.web_url()
    with pytest.raises(RuntimeError, match="BOOKAMATE_SUBDOMAIN"):
        account.settings.web_url()


@pytest.mark.parametrize("client_class", VARIANTS)
def test_bookings_link_to_all_months(client_class: type[AsyncClient | Client]) -> None:
    client = client_class(username="dev", api_key="dummy", subdomain="example")

    assert (
        client.account("at", 2026).bookings.web_url()
        == "https://example.bookamat.com/at/2026/buchungen/alle-monate/"
    )


@pytest.mark.parametrize("client_class", VARIANTS)
def test_a_booking_links_to_its_edit_page(client_class: type[AsyncClient | Client]) -> None:
    client = client_class(username="dev", api_key="dummy", subdomain="example")

    assert (
        client.account("at", 2026).bookings.item_web_url(6782)
        == "https://example.bookamat.com/at/2026/buchung/6782/editieren/"
    )
