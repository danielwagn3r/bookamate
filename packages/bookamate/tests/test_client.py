"""Configuration of both client variants."""

from pathlib import Path

import pytest

from bookamate import AsyncClient, Client

VARIANTS = [AsyncClient, Client]


@pytest.mark.parametrize("client_class", VARIANTS)
def test_reads_bookamate_variables_when_no_arguments_are_given(
    client_class: type[AsyncClient | Client], bookamate_mock_env: dict[str, str]
) -> None:
    client = client_class()

    assert client.base_url == bookamate_mock_env["BOOKAMATE_BASE_URL"]


@pytest.mark.parametrize("client_class", VARIANTS)
def test_arguments_win_over_bookamate_variables(
    client_class: type[AsyncClient | Client], bookamate_mock_env: dict[str, str]
) -> None:
    client = client_class(base_url="http://example.test/api/v1/")

    assert client.base_url == "http://example.test/api/v1/"


@pytest.mark.parametrize("client_class", VARIANTS)
def test_defaults_to_bookamat(
    client_class: type[AsyncClient | Client], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BOOKAMATE_USERNAME", "dev")
    monkeypatch.setenv("BOOKAMATE_API_KEY", "dummy")

    client = client_class()

    assert client.base_url == "https://www.bookamat.com/api/v1/"


@pytest.mark.parametrize("client_class", VARIANTS)
def test_an_empty_variable_counts_as_unset(
    client_class: type[AsyncClient | Client],
    bookamate_mock_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BOOKAMATE_BASE_URL", "")

    client = client_class()

    assert client.base_url == "https://www.bookamat.com/api/v1/"


@pytest.mark.parametrize("client_class", VARIANTS)
@pytest.mark.parametrize("missing", ["BOOKAMATE_USERNAME", "BOOKAMATE_API_KEY"])
def test_names_the_missing_variable(
    client_class: type[AsyncClient | Client],
    missing: str,
    bookamate_mock_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(missing)

    with pytest.raises(RuntimeError, match=missing):
        client_class()


@pytest.mark.parametrize("client_class", VARIANTS)
def test_never_reads_a_dotenv_file(
    client_class: type[AsyncClient | Client],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / ".env").write_text("BOOKAMATE_USERNAME=dev\nBOOKAMATE_API_KEY=dummy\n")
    monkeypatch.chdir(tmp_path)

    with pytest.raises(RuntimeError, match="BOOKAMATE_USERNAME"):
        client_class()


@pytest.mark.parametrize("client_class", VARIANTS)
def test_rejects_empty_credentials(client_class: type[AsyncClient | Client]) -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        client_class(username="dev", api_key="")


@pytest.mark.parametrize("client_class", VARIANTS)
def test_repr_leaves_out_the_api_key(client_class: type[AsyncClient | Client]) -> None:
    client = client_class(username="dev", api_key="secret-key")

    assert "secret-key" not in repr(client)


@pytest.mark.parametrize("client_class", VARIANTS)
def test_web_url_links_into_the_subdomains_web_ui(
    client_class: type[AsyncClient | Client],
) -> None:
    client = client_class(username="dev", api_key="dummy", subdomain="example")

    assert client.web_url("at", 2026) == "https://example.bookamat.com/at/2026/dashboard/"


@pytest.mark.parametrize("client_class", VARIANTS)
def test_web_url_takes_a_page_path(client_class: type[AsyncClient | Client]) -> None:
    client = client_class(username="dev", api_key="dummy", subdomain="Example")

    assert (
        client.web_url("AT", 2026, "/bookings/") == "https://example.bookamat.com/at/2026/bookings/"
    )


@pytest.mark.parametrize("client_class", VARIANTS)
def test_web_url_needs_a_subdomain(client_class: type[AsyncClient | Client]) -> None:
    client = client_class(username="dev", api_key="dummy")

    with pytest.raises(RuntimeError, match="BOOKAMATE_SUBDOMAIN"):
        client.web_url("at", 2026)


@pytest.mark.parametrize("client_class", VARIANTS)
@pytest.mark.parametrize("subdomain", ["evil.com/x", "a.b", "-example", "exa mple"])
def test_rejects_a_subdomain_that_is_not_a_dns_label(
    client_class: type[AsyncClient | Client], subdomain: str
) -> None:
    with pytest.raises(ValueError, match="subdomain"):
        client_class(username="dev", api_key="dummy", subdomain=subdomain)


@pytest.mark.parametrize("client_class", VARIANTS)
def test_web_url_rejects_a_country_that_is_not_a_code(
    client_class: type[AsyncClient | Client],
) -> None:
    client = client_class(username="dev", api_key="dummy", subdomain="example")

    with pytest.raises(ValueError, match="two-letter"):
        client.web_url("at/../x", 2026)


@pytest.mark.parametrize("client_class", VARIANTS)
def test_reads_the_subdomain(
    client_class: type[AsyncClient | Client],
    bookamate_mock_env: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BOOKAMATE_SUBDOMAIN", "example")

    client = client_class()

    assert client.subdomain == "example"


@pytest.mark.parametrize("client_class", VARIANTS)
def test_leaves_the_subdomain_unset(
    client_class: type[AsyncClient | Client], bookamate_mock_env: dict[str, str]
) -> None:
    client = client_class()

    assert client.subdomain is None
