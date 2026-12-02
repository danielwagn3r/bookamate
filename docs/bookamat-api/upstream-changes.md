# Upstream docs changes

Every version of the upstream bookamat docs in `docs/bookamat-api/upstream/` (gitignored, one folder per version, `latest` points at the newest) gets an entry here, newest first. `scripts/fetch_api_docs.py` writes the entry when a fetch finds changes: the upstream changelog entries since the previous version, and the evidence from comparing the two folders, with a note for each changed page the changelog entries don't name by its title or file name. The first fetch on a machine without a mirror has nothing to compare with and adds no entry. Before committing, check the noted pages with `diff -r`, add a row to the [impact table](impact.md) for each change that touches our code, and fill in `Affects:` with those rows, or "nothing in current code". The impact table, not this log, tracks what the changes mean for our code and whether that is handled.

## 2026-11-30T160515Z

Compared with nothing: the refresh on 2026-11-30 overwrote the previous mirror in place, so the earlier version and its diff are lost (#36).

Upstream changelog entry of 2026-11-30, quoted from `changelog.txt`:

```text
2026-11-30

neu Buchungen und Anlagen, die über die API hinzugefügt oder
bearbeitet werden, erhalten jetzt ebenfalls einen Eintrag in der
Änderungsgeschichte (analog zum Web-Interface).

neu Dokumentation der Abschreibungsarten. Die IDs können je
Jahrespaket unterschiedlich sein.

geändert Pro User wird nur noch ein Request gleichzeitig verarbeitet.
Parallele Requests darüber hinaus werden mit dem Statuscode 429
abgelehnt (siehe Parallele Requests).

geändert Zusätzlich zum Limit pro Tag ist die Anzahl der Zugriffe auch
pro Stunde begrenzt. Bei Überschreitung wird der Statuscode 429 mit
dem Header Retry-After zurückgegeben.

geändert Bei vatin werden ungültige Zeichen entfernt (erlaubt sind
Buchstaben, Ziffern, Punkt, Bindestrich und Leerzeichen), bei
description werden HTML-Tags entfernt.

geändert Anhänge und Tags einer Buchung in einem gesperrten
Buchungsmonat können nicht mehr hinzugefügt, bearbeitet oder gelöscht
werden, es wird der Statuscode 400 zurückgegeben.

geändert Importierte Buchungen (Status "4") können nicht mehr geändert
werden, es wird der Statuscode 405 zurückgegeben. Um einen Import zu
buchen, wird eine neue Buchung hinzugefügt und der Import optional
gelöscht.

geändert Beim Wiederherstellen wird die Buchung vollständig geprüft.
Ist sie ungültig (z.B. wegen eines deaktivierten Kontos), wird der
Statuscode 400 zurückgegeben.

geändert Die Felder foreign_business_base, country_dep und country_rec
sind nur mit einem Umsatzsteuerkonto aus dem Bereich IOSS/EU-OSS
erlaubt, sonst wird der Statuscode 400 zurückgegeben.

geändert Fehlermeldungen zu einzelnen Beträgen (amounts) einer Buchung
werden als Objekt mit dem Index des Betrags als Schlüssel
zurückgegeben, es werden nur fehlerhafte Beträge angeführt (z.B.
{"amounts": {"1": {"amount": ["A valid number is required."]}}}).
Bisher wurde eine Liste mit einem Eintrag je Betrag zurückgegeben
(z.B. {"amounts": [{}, {"amount": ["A valid number is required."]}]}).

korrigiert Die Felder foreign_business_base, country_dep und
country_rec werden beim hinzufügen und/oder anlegen einer Buchung
jetzt korrekt gespeichert.

korrigiert Eine bereits gelöschte Buchung (Status "3") kann nicht
nochmals gelöscht werden, es wird der Statuscode 405 zurückgegeben.

korrigiert Wird die Datei eines Anhangs ersetzt, werden Vorschau und
Analyse der bisherigen Datei entfernt.

korrigiert Dokumentation Anlagen: Die Detail-URL lautet
/inventories/{id}/ (bisher falsch als /inventory/{id}/ angegeben), die
Möglichkeiten für deductibility_type waren veraltet, die erlaubten
Werte für deductibility_years je Abschreibungsart sind ergänzt und das
PATCH-Beispiel war kein gültiges JSON.

korrigiert Das Land (country) einer Buchung muss zu den
Umsatzsteuerkonten der Beträge passen. Bei einem unpassenden Land wird
der Statuscode 400 zurückgegeben.

korrigiert Für country_dep und country_rec sind nur noch EU-Länder und
AT erlaubt.

korrigiert Pro Buchung sind maximal 10 Beträge (amounts) erlaubt
(bisher 3).

korrigiert Mehrere Beträge einer Buchung dürfen dasselbe Steuerkonto,
Umsatzsteuerkonto und denselben Steuersatz haben.

korrigiert Für tax_percent werden nur noch Werte von 0.00 bis 100.00
akzeptiert (wie dokumentiert).

korrigiert Eine Buchung in einem gesperrten Buchungsmonat kann nicht
mehr bearbeitet, gelöscht oder wiederhergestellt werden, es wird der
Statuscode 400 zurückgegeben.

korrigiert Bei Anlagen mit der Abschreibungsart "Degressiv" muss
deductibility_switch_year innerhalb der Nutzungsdauer liegen (Jahr der
Inbetriebnahme + 1 bis Jahr der Inbetriebnahme + deductibility_years -
1). Bei einem ungültigen Jahr wird der Statuscode 400 zurückgegeben.
```

Evidence: all 17 pages changed, line counts unknown. The changelog entry names `bookings`, `changelog`, `inventories`, `purchasetax_accounts`, `tags` and `user`. Of the other eleven, the entry's new rate limits and "Parallele Requests" probably explain `basics` and `general`, which describe them, and its "Abschreibungsarten" probably `configuration`. Without the previous version, the changes to `attachments_bookings`, `attachments_inventories`, `bank_accounts`, `cost_accounts`, `cost_centres`, `foreign_business_bases`, `tags_bookings` and `tags_inventories` can't be explained.

Affects: rows in the [impact table](impact.md) for parallel requests, the hourly limit, `amounts` field errors, the change history and depreciation types. The other changes touch resources the code doesn't cover yet.
