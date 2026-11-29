"""Configuration of both client variants."""

import pytest

from bookamate import AsyncClient, Client

VARIANTS = [AsyncClient, Client]


@pytest.mark.parametrize("client_class", VARIANTS)
def test_from_env_reads_bookamate_variables(
    client_class: type[AsyncClient | Client], bookamate_mock_env: dict[str, str]
) -> None:
    client = client_class.from_env()

    assert client.base_url == bookamate_mock_env["BOOKAMATE_BASE_URL"]


@pytest.mark.parametrize("client_class", VARIANTS)
def test_from_env_defaults_to_bookamat(
    client_class: type[AsyncClient | Client], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BOOKAMATE_USERNAME", "dev")
    monkeypatch.setenv("BOOKAMATE_API_KEY", "dummy")
    monkeypatch.delenv("BOOKAMATE_BASE_URL", raising=False)

    client = client_class.from_env()

    assert client.base_url == "https://www.bookamat.com/api/v1/"


@pytest.mark.parametrize("client_class", VARIANTS)
@pytest.mark.parametrize("missing", ["BOOKAMATE_USERNAME", "BOOKAMATE_API_KEY"])
def test_from_env_names_the_missing_variable(
    client_class: type[AsyncClient | Client],
    missing: str,
    bookamate_mock_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(missing)

    with pytest.raises(RuntimeError, match=missing):
        client_class.from_env()


@pytest.mark.parametrize("client_class", VARIANTS)
def test_rejects_empty_credentials(client_class: type[AsyncClient | Client]) -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        client_class(username="dev", api_key="")


@pytest.mark.parametrize("client_class", VARIANTS)
def test_repr_leaves_out_the_api_key(client_class: type[AsyncClient | Client]) -> None:
    client = client_class(username="dev", api_key="secret-key")

    assert "secret-key" not in repr(client)


@pytest.mark.parametrize("client_class", VARIANTS)
def test_web_url_links_into_the_accounts_web_ui(client_class: type[AsyncClient | Client]) -> None:
    client = client_class(username="dev", api_key="dummy", account="example")

    assert client.web_url("at", 2026) == "https://example.bookamat.com/at/2026/dashboard/"


@pytest.mark.parametrize("client_class", VARIANTS)
def test_web_url_takes_a_page_path(client_class: type[AsyncClient | Client]) -> None:
    client = client_class(username="dev", api_key="dummy", account="Example")

    assert (
        client.web_url("AT", 2026, "/bookings/") == "https://example.bookamat.com/at/2026/bookings/"
    )


@pytest.mark.parametrize("client_class", VARIANTS)
def test_web_url_needs_an_account(client_class: type[AsyncClient | Client]) -> None:
    client = client_class(username="dev", api_key="dummy")

    with pytest.raises(RuntimeError, match="BOOKAMATE_ACCOUNT"):
        client.web_url("at", 2026)


@pytest.mark.parametrize("client_class", VARIANTS)
@pytest.mark.parametrize("account", ["evil.com/x", "a.b", "", "-example", "exa mple"])
def test_rejects_an_account_that_is_not_a_subdomain(
    client_class: type[AsyncClient | Client], account: str
) -> None:
    with pytest.raises(ValueError, match="subdomain"):
        client_class(username="dev", api_key="dummy", account=account)


@pytest.mark.parametrize("client_class", VARIANTS)
def test_web_url_rejects_a_country_that_is_not_a_code(
    client_class: type[AsyncClient | Client],
) -> None:
    client = client_class(username="dev", api_key="dummy", account="example")

    with pytest.raises(ValueError, match="two-letter"):
        client.web_url("at/../x", 2026)


@pytest.mark.parametrize("client_class", VARIANTS)
def test_from_env_reads_the_account(
    client_class: type[AsyncClient | Client],
    bookamate_mock_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BOOKAMATE_ACCOUNT", "example")

    client = client_class.from_env()

    assert client.account == "example"


@pytest.mark.parametrize("client_class", VARIANTS)
def test_from_env_leaves_the_account_unset(
    client_class: type[AsyncClient | Client],
    bookamate_mock_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BOOKAMATE_ACCOUNT", raising=False)

    client = client_class.from_env()

    assert client.account is None
