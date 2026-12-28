"""Reports: the tax returns bookamat calculates (upstream ``reports.txt``).

Field names are bookamat's: ``index_022`` is the figure 022 (Kennzahl) of the form. Unlike
the other models, the field descriptions go into the JSON schema, since the names alone say
nothing: they are written in Markdown with single backticks.

A figure upstream documents only for certain year packages is ``None`` where bookamat leaves
it out; any other is required (docs/bookamat-api/reports.md, "Figures per year package").
"""

from datetime import date
from decimal import Decimal

from pydantic import ConfigDict

from bookamate.models._base import Nested, Response


class PurchaseTaxFigures(Response):
    """The VAT figures the UVA and the U1 share, in euros."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    date_from: date
    """First day of the period (Zeitraum)."""
    date_until: date
    """Last day of the period (Zeitraum)."""

    index_000: Decimal
    """000: total taxable amount of supplies of goods and services (Lieferungen und sonstige
    Leistungen)."""
    index_001: Decimal
    """001: plus own consumption (Eigenverbrauch)."""
    index_021: Decimal
    """021: less sales for which the recipient owes the VAT (reverse charge, Steuerschuld, § 19
    Abs. 1 zweiter Satz, 1a, 1b, 1c, 1d und 1e)."""
    index_income_sum: Decimal
    """Sum of 000 and 001 less 021 (Summe)."""

    index_011: Decimal
    """011: of the sum, exempt with input tax deduction: exports (Ausfuhrlieferungen)."""
    index_015: Decimal
    """015: of the sum, exempt with input tax deduction: sales under § 6 Abs. 1 Z 2 bis 6 and
    § 23 Abs. 5."""
    index_017: Decimal
    """017: of the sum, exempt with input tax deduction: intra-Community supplies of goods
    (innergemeinschaftliche Lieferungen)."""
    index_016: Decimal
    """016: of the sum, exempt without input tax deduction: small businesses (Kleinunternehmen,
    § 6 Abs. 1 Z 27)."""
    index_020: Decimal
    """020: of the sum, exempt without input tax deduction: other sales under § 6 Abs. 1; the
    form also asks for the number (Z), which bookamat doesn't give."""

    index_022: Decimal
    """022: sales at the standard rate of 20 % (Normalsteuersatz), taxable amount."""
    index_022_tax: Decimal
    """022: sales at the standard rate of 20 % (Normalsteuersatz), VAT."""
    index_029: Decimal
    """029: sales at the reduced rate of 10 % (ermäßigter Steuersatz), taxable amount."""
    index_029_tax: Decimal
    """029: sales at the reduced rate of 10 % (ermäßigter Steuersatz), VAT."""
    index_006: Decimal
    """006: sales at the reduced rate of 13 % (ermäßigter Steuersatz), taxable amount."""
    index_006_tax: Decimal
    """006: sales at the reduced rate of 13 % (ermäßigter Steuersatz), VAT."""
    index_009: Decimal | None = None
    """009: sales at the reduced rate of 5 % (COVID, § 28 Abs. 52 Z 1), taxable amount. Only in
    the packages 2020 and 2021, else `null`."""
    index_009_tax: Decimal | None = None
    """009: sales at the reduced rate of 5 % (COVID, § 28 Abs. 52 Z 1), VAT. Only in the
    packages 2020 and 2021, else `null`."""
    index_124: Decimal | None = None
    """124: sales at the reduced rate of 4.9 % (ermäßigter Steuersatz), taxable amount. Only in
    packages from 2026 on, else `null`."""
    index_124_tax: Decimal | None = None
    """124: sales at the reduced rate of 4.9 % (ermäßigter Steuersatz), VAT. Only in packages
    from 2026 on, else `null`."""

    index_057_tax: Decimal
    """057: VAT owed as the recipient (reverse charge, Steuerschuld, § 19 Abs. 1 zweiter Satz, 1c,
    1e and Art. 25 Abs. 5)."""
    index_048_tax: Decimal
    """048: VAT owed as the recipient of construction work (Bauleistungen, § 19 Abs. 1a)."""
    index_032_tax: Decimal
    """032: VAT owed as the recipient of scrap and waste (Schrott und Abfallstoffe, § 19
    Abs. 1d)."""

    index_070: Decimal
    """070: total taxable amount of intra-Community acquisitions (innergemeinschaftliche
    Erwerbe)."""
    index_072: Decimal
    """072: intra-Community acquisitions at 20 % (innergemeinschaftliche Erwerbe), taxable
    amount."""
    index_072_tax: Decimal
    """072: intra-Community acquisitions at 20 % (innergemeinschaftliche Erwerbe), VAT."""
    index_073: Decimal
    """073: intra-Community acquisitions at 10 % (innergemeinschaftliche Erwerbe), taxable
    amount."""
    index_073_tax: Decimal
    """073: intra-Community acquisitions at 10 % (innergemeinschaftliche Erwerbe), VAT."""
    index_008: Decimal
    """008: intra-Community acquisitions at 13 % (innergemeinschaftliche Erwerbe), taxable
    amount."""
    index_008_tax: Decimal
    """008: intra-Community acquisitions at 13 % (innergemeinschaftliche Erwerbe), VAT."""
    index_010: Decimal | None = None
    """010: intra-Community acquisitions at 5 % (innergemeinschaftliche Erwerbe, COVID, § 28 Abs. 52
    Z 1), taxable amount. Only in the packages 2020 and 2021, else `null`."""
    index_010_tax: Decimal | None = None
    """010: intra-Community acquisitions at 5 % (innergemeinschaftliche Erwerbe, COVID, § 28 Abs. 52
    Z 1), VAT. Only in the packages 2020 and 2021, else `null`."""
    index_125: Decimal | None = None
    """125: intra-Community acquisitions at 4.9 % (innergemeinschaftliche Erwerbe), taxable amount.
    Only in packages from 2026 on, else `null`."""
    index_125_tax: Decimal | None = None
    """125: intra-Community acquisitions at 4.9 % (innergemeinschaftliche Erwerbe), VAT. Only in
    packages from 2026 on, else `null`."""

    index_060_tax: Decimal
    """060: total input tax (Vorsteuer), without the amounts listed separately below it."""
    index_061_tax: Decimal
    """061: input tax from import VAT paid in cash to customs (entrichtete
    Einfuhrumsatzsteuer)."""
    index_083_tax: Decimal
    """083: input tax from import VAT owed and booked to the tax account (auf dem Abgabenkonto
    verbuchte Einfuhrumsatzsteuer)."""
    index_065_tax: Decimal
    """065: input tax from intra-Community acquisitions (innergemeinschaftlicher Erwerb)."""
    index_066_tax: Decimal
    """066: input tax for the VAT owed as the recipient in 057 (reverse charge, Vorsteuern
    betreffend die Steuerschuld)."""
    index_082_tax: Decimal
    """082: input tax for the VAT owed on construction work in 048 (Bauleistungen)."""
    index_089_tax: Decimal
    """089: input tax for the VAT owed on scrap and waste in 032 (Schrott und Abfallstoffe)."""
    index_067_tax: Decimal
    """067: correction under § 16 (Berichtigung)."""
    index_090_tax: Decimal
    """090: other corrections (Sonstige Berichtigungen)."""
    index_095_tax: Decimal
    """095: the VAT payable (Zahllast), or if negative the credit (Gutschrift)."""


class UvaReport(PurchaseTaxFigures):
    """The advance VAT return (Umsatzsteuervoranmeldung, UVA) of a month, quarter or year.

    Amounts are in euros; `index_…` is the form's figure (Kennzahl) of that number, `…_tax`
    the tax rather than the taxable amount.
    """


class U1Report(PurchaseTaxFigures):
    """The annual VAT return (Umsatzsteuererklärung, U1).

    Amounts are in euros; `index_…` is the form's figure (Kennzahl) of that number, `…_tax`
    the tax rather than the taxable amount.
    """

    chambercontribution: bool
    """Whether the user has to pay the chamber contribution (Kammerumlagepflicht)."""
    chambercontribution_paid: Decimal | None
    """The chamber contribution paid (Entrichtete Kammerumlage), or `null`."""


class ZmEntry(Nested):
    """The sales to one customer in another EU country, of one kind."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    vatin: str
    """The customer's VAT number (UID)."""
    amount: Decimal
    """The sum of the taxable amounts (Bemessungsgrundlagen), rounded to whole euros."""
    service: bool
    """`true` for services (sonstige Leistungen), `false` for intra-Community supplies of goods
    (innergemeinschaftliche Lieferungen)."""
    purchasetax_account: int
    """The id of the user's purchase tax account (Umsatzsteuerkonto); the first booking's, if
    the customer's bookings have several."""


class ZmReport(Response):
    """The recapitulative statement (Zusammenfassende Meldung, ZM) of a month, quarter or year.

    It lists the sales to businesses in other EU countries.
    """

    model_config = ConfigDict(use_attribute_docstrings=True)

    date_from: date
    """First day of the period (Zeitraum)."""
    date_until: date
    """Last day of the period (Zeitraum)."""
    results: list[ZmEntry]
    """One entry per VAT number and kind (goods or services)."""


class E1aReport(Response):
    """The income tax return's annex for the self-employed (Einkommensteuererklärung, E1a).

    Always for the whole year. Amounts are in euros; `index_…` is the form's figure (Kennzahl)
    of that number.
    """

    model_config = ConfigDict(use_attribute_docstrings=True)

    costcentre: int | None
    """The id of the cost centre (Kostenstelle) the report is limited to, else `null`."""
    tag: int | None
    """The id of the tag the report is limited to, else `null`."""

    index_9040: Decimal
    """9040: income from goods and services (Betriebseinnahmen, Leistungen & Waren)."""
    index_9050: Decimal
    """9050: income reported by the payer under § 109a EStG (e.g. freie Dienstverträge)."""
    index_9060: Decimal
    """9060: sale and withdrawal of fixed assets (Verkauf & Entnahme von Anlagegütern)."""
    index_9090: Decimal
    """9090: other income (Übrige Betriebseinnahmen)."""
    income_sum: Decimal
    """Total income (Summe der Betriebseinnahmen)."""

    index_9100: Decimal
    """9100: goods, raw materials and supplies (Waren, Rohstoffe, Hilfsstoffe)."""
    index_9110: Decimal
    """9110: services bought in (Fremdleistungen)."""
    index_9120: Decimal
    """9120: staff costs for employees (Personalaufwand für Angestellte)."""
    index_9130: Decimal
    """9130: depreciation of fixed assets (Abschreibungen auf das Anlagevermögen, e.g. AfA,
    geringwertige Wirtschaftsgüter)."""
    index_9134: Decimal | None = None
    """9134: declining-balance depreciation (Degressive Absetzung für Abnutzung, § 7 Abs. 1a).
    Only in packages from 2020 on, else `null`."""
    index_9135: Decimal | None = None
    """9135: accelerated depreciation of buildings (Beschleunigte Gebäudeabschreibung, § 8
    Abs. 1a). Only in packages from 2020 on, else `null`."""
    index_9150: Decimal
    """9150: maintenance and cleaning by others (Instandhaltung/Reinigung durch
    Fremdleister)."""
    index_9160: Decimal
    """9160: travel costs, with mileage and daily allowances (Reise- und Fahrtkosten inkl.
    Kilometergeld und Diäten)."""
    index_9165: Decimal | None = None
    """9165: flat rate of 50 % of a weekly, monthly or annual ticket for public transport
    (Massenbeförderungsmittel). Only in packages from 2022 on, else `null`."""
    index_9170: Decimal
    """9170: actual vehicle costs, without depreciation, leasing and mileage allowance
    (Tatsächliche Kfz-Kosten)."""
    index_9180: Decimal
    """9180: rent and leasing (Miete und Pacht, Leasing)."""
    index_9190: Decimal
    """9190: commissions to others, licence fees (Provisionen an Dritte, Lizenzgebühren)."""
    index_9200: Decimal
    """9200: advertising, entertainment and donations (Werbe- und Repräsentationskosten,
    Spenden)."""
    index_9210: Decimal
    """9210: residual book value of assets disposed of (Restbuchwerte abgegangener/verkaufter
    Anlagen)."""
    index_9275: Decimal | None = None
    """9275: costs of a study at home (Arbeitszimmer); excludes 9215, 9216 and 9217. Only in
    packages from 2021 on, else `null`."""
    index_9215: Decimal | None = None
    """9215: small flat rate for working at home (Kleines Arbeitsplatzpauschale); excludes 9275
    and 9217. Only in packages from 2022 on, else `null`."""
    index_9216: Decimal | None = None
    """9216: ergonomic furniture (Ergonomisch geeignetes Mobiliar); excludes 9275 and 9217. Only
    in packages from 2022 on, else `null`."""
    index_9217: Decimal | None = None
    """9217: large flat rate for working at home (Großes Arbeitsplatzpauschale); excludes 9275,
    9215 and 9216. Only in packages from 2022 on, else `null`."""
    index_9220: Decimal
    """9220: interest and similar expenses (Zinsen und ähnliche Aufwendungen)."""
    index_9225: Decimal
    """9225: social insurance contributions (Sozialversicherungsbeiträge)."""
    index_9243: Decimal
    """9243: business donations to privileged institutions (begünstigte Einrichtungen)."""
    index_9244: Decimal
    """9244: business donations to charities (mildtätige Organisationen)."""
    index_9245: Decimal
    """9245: business donations for the environment and animals (Umwelt, Tiere)."""
    index_9246: Decimal
    """9246: business donations to fire brigades (Feuerwehren)."""
    index_9230: Decimal
    """9230: other expenses (Übrige Betriebsausgaben)."""
    index_9259: Decimal
    """9259: flat-rate expenses (Pauschalierte Betriebsausgaben)."""
    expense_sum: Decimal
    """Total expenses (Summe der Betriebsausgaben)."""

    profitloss: Decimal
    """Profit, or if negative loss, before the exemptions (Gewinn/Verlust vor
    Freibeträgen)."""
    index_9221: Decimal
    """9221: basic exemption (Grundfreibetrag)."""
    index_9227: Decimal
    """9227: exemption for investments in assets (Investitionsbedingter Gewinnfreibetrag für
    Wirtschaftsgüter)."""
    index_9229: Decimal
    """9229: exemption for investments in securities (Investitionsbedingter Gewinnfreibetrag für
    Wertpapiere)."""
    index_9276: Decimal | None = None
    """9276: investment allowance of 10 % (Investitionsfreibetrag). Only in packages from 2023
    on, else `null`."""
    index_9277: Decimal | None = None
    """9277: ecological investment allowance of 15 % (Öko-Investitionsfreibetrag). Only in
    packages from 2023 on, else `null`."""
    index_9344: Decimal | None = None
    """9344: temporarily raised investment allowance of 20 % (Befristet erhöhter
    Investitionsfreibetrag). Only in the packages 2025 and 2026, else `null`."""
    index_9345: Decimal | None = None
    """9345: temporarily raised ecological investment allowance of 22 % (Befristet erhöhter
    Öko-Investitionsfreibetrag). Only in the packages 2025 and 2026, else `null`."""
    exemption_sum: Decimal
    """Total exemptions (Summe der Freibeträge)."""
    total: Decimal
    """Taxable profit, or if negative loss (Steuerlicher Gewinn/Verlust)."""
