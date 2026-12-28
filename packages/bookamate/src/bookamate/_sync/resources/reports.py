# Generated from _async/ by scripts/generate_sync.py. Do not edit.
"""Reports (upstream ``reports.txt``): the tax returns bookamat calculates.

Never cached by the client: every call sends a request.
"""

from bookamate._query import check_one_of, check_range, query
from bookamate._sync._resource import SingleObject
from bookamate._sync._transport import Transport
from bookamate._web import AccountPaths
from bookamate.models import E1aReport, U1Report, UvaReport, ZmReport


class Reports:
    """The tax returns bookamat calculates from the Account's bookings (Reports)."""

    def __init__(self, transport: Transport, paths: AccountPaths) -> None:
        self._uva = SingleObject(transport, paths.api_path("reports/uva/"), UvaReport)
        self._u1 = SingleObject(transport, paths.api_path("reports/u1/"), U1Report)
        self._zm = SingleObject(transport, paths.api_path("reports/zm/"), ZmReport)
        self._e1a = SingleObject(transport, paths.api_path("reports/e1a/"), E1aReport)

    def uva(self, *, month: int | None = None, quarter: int | None = None) -> UvaReport:
        """Return the advance VAT return (Umsatzsteuervoranmeldung, UVA).

        Without ``month`` and ``quarter`` it covers the whole year, whatever period the
        user files for (``Setting.purchasetax_range``).

        Args:
            month: Only this month, from 1 to 12.
            quarter: Only this quarter, from 1 to 4; not together with ``month``.

        Raises:
            ValueError: If both are given or one is out of range; nothing is sent.
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        return self._uva.get(_period(month, quarter))

    def u1(self) -> U1Report:
        """Return the annual VAT return (Umsatzsteuererklärung, U1).

        Raises:
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        return self._u1.get({})

    def zm(self, *, month: int | None = None, quarter: int | None = None) -> ZmReport:
        """Return the recapitulative statement (Zusammenfassende Meldung, ZM).

        Without ``month`` and ``quarter`` it covers the whole year, whatever period the
        user files for (``Setting.ic_report_range``).

        Args:
            month: Only this month, from 1 to 12.
            quarter: Only this quarter, from 1 to 4; not together with ``month``.

        Raises:
            ValueError: If both are given or one is out of range; nothing is sent.
            BookamatError: If bookamat answers with an error status (``api:<status>``),
                or with an answer that doesn't fit the model (``client:invalid_response``).
        """
        return self._zm.get(_period(month, quarter))

    def e1a(self, *, costcentre: int | None = None, tag: int | None = None) -> E1aReport:
        """Return the income tax return's annex (Einkommensteuererklärung, E1a).

        It always covers the whole year. bookamat accepts only cost centres and tags
        activated for filtering in reports, and the API doesn't show which ones are.

        Args:
            costcentre: Only the bookings of this cost centre's id.
            tag: Only the bookings with this tag's id; not together with ``costcentre``.

        Raises:
            ValueError: If both are given; nothing is sent.
            BookamatError: If bookamat answers with an error status, e.g. ``api:400``
                for a cost centre or tag it doesn't accept, or with an answer that
                doesn't fit the model (``client:invalid_response``).
        """
        check_one_of(costcentre=costcentre, tag=tag)
        return self._e1a.get(query({"costcentre": costcentre, "tag": tag}))


def _period(month: int | None, quarter: int | None) -> dict[str, str | int]:
    """The query for a month, a quarter or, without either, the whole year.

    Raises:
        ValueError: If both are given or one is out of range.
    """
    check_one_of(month=month, quarter=quarter)
    check_range("month", month, 12)
    check_range("quarter", quarter, 4)
    return query({"month": month, "quarter": quarter})
