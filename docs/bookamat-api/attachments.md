# Attachments: our notes

Notes on the upstream pages `upstream/latest/attachments_bookings.txt` (Anhänge zu Buchungen) and `attachments_inventories.txt` (Anhänge zu Anlagen). Upstream is the reference; this file records what the live API shows where upstream is unclear or says nothing. The client reads them with `client.account(...).booking_attachments` and `.inventory_attachments` (`list`, `get`, `download`); the MCP server with `list_attachments`, `get_attachment` and `download_attachment`. `download_attachment` sends the file once, as an embedded resource (`blob`, `mimeType`) beside the JSON, which holds the attachment and `mimetype` only: in the JSON the Base64 content would reach the model twice, as structured content and as its text.

## List, detail and download

- **Verified:** 2026-12-05, run by the maintainer via `scripts/probe_api.py`, GET on the list, detail and download URL of both pages; shapes only, no file content recorded (`live/2026-12-05T193050Z/attachments_bookings/reads.json`, `attachments_inventories/reads.json`).
- **Live:** as upstream documents: list and detail answer `id`, `booking` (or `inventory`), `name`, `size`; the download adds `mimetype` and `file`, the content Base64-encoded.
- `mimetype`: upstream lists 20 types ("String (Auswahl)"). The client keeps it a `str`, not a `Choice`: a type bookamat adds later would otherwise make the whole download fail, and the code needs no meaning beyond itself.
- **Order without `ordering`:** `"id"`, as upstream documents since 2026-12-21 and as `bookamate-mock` already orders; not verified live, since the probe records shapes only.
- **`ordering` by `name` and `size`:** upstream listed both before, but bookamat ignored them; the changelog of 2026-12-21 says they are applied now. `list_attachments` offers both. Not verified live.

## `file` is write-only

- **Upstream:** `file` is a field of the write requests ("Buchungsanhang hinzufügen", "… ändern") and of the download, not of the list or detail answer.
- **Live:** `OPTIONS` lists `file` as writable (`"read_only": false`) on the list and detail URL; their GET answers don't send it. Django REST Framework's metadata has no mark for write-only fields.
- **In `scripts/check_models.py`:** named "write-only per OPTIONS and GET: 'file'" for `BookingAttachment` and `InventoryAttachment`, not counted as a difference (#93): the list models leave `file` out, the download models (`BookingAttachmentDownload`, `InventoryAttachmentDownload`) have it.

## Name length

- **Upstream:** the attachment pages give `name` max. 50 characters; `inventories.txt`, "Felder (attachments)", gave 200 and gives 50 since 2026-12-21.
- **Live:** `OPTIONS` says `max_length` 50 for writes.
- **Reported upstream:** #32, section 6; resolved on 2026-12-21.

## In `bookamate-mock`

- The attachments are those its bookings and inventories list: `/bookings/attachments/` and `/inventories/attachments/` are made from them, with the owner's id.
- A download answers a `mimetype` guessed from the file name's extension and upstream's example content, `Ym9va2FtYXQgdGVzdA==` ("bookamat test"), whatever `size` says.
