"""Google Sheets access: cached reads and a few deliberately narrow writes.

Writes are limited to appending a row and creating a tab. Nothing here edits or
deletes existing cells. Values are stored with valueInputOption=RAW, so text such as
"=1+1" is kept as literal text and can never run as a formula.
"""
import logging
import math
import re
import threading
import time
from datetime import date, datetime, timezone

import google_auth_httplib2
import httplib2
from google.oauth2 import service_account
from googleapiclient.discovery import build

from app.config import Settings

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
MAX_TEXT = 2000
EPOCH = date(1899, 12, 30)  # Google Sheets day 0
log = logging.getLogger(__name__)

READ_ERROR = "Cannot read the spreadsheet. Check the ID, the sharing settings and the credentials file."
WRITE_ERROR = "Cannot save to the spreadsheet. Check that the service account has Editor access."
NOT_FOUND = "Spreadsheet not found. Check the spreadsheet ID in .env (copy it again from the sheet's URL)."
OFFICE_FILE = "This is an uploaded Excel file, not a Google Sheet. In Google Sheets choose File > Save as Google Sheets, then use the new spreadsheet ID and share it with the service account."
NO_ACCESS = "The service account has no access. Share the spreadsheet with its email as Editor, and check that the key file belongs to that account."


class SheetsError(Exception):
    """Safe to show to users: contains no credentials or internal detail."""


def sheet_value(value):
    """Convert a Python value into something safe to store with RAW input."""
    if value is None:
        return ""
    if isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Number is not finite.")
        return value
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return (value - EPOCH).days  # serial number; the column's format shows it as a date
    text = "".join(ch for ch in str(value) if ch.isprintable() or ch in "\n\t")
    return text.strip()[:MAX_TEXT]


def quote(name: str) -> str:
    return "'" + name.replace("'", "''") + "'"


def build_service(credentials, settings: Settings):
    if isinstance(credentials, dict):
        creds = service_account.Credentials.from_service_account_info(credentials, scopes=SCOPES)
    else:
        creds = service_account.Credentials.from_service_account_file(str(credentials), scopes=SCOPES)
    http = google_auth_httplib2.AuthorizedHttp(
        creds, http=httplib2.Http(timeout=settings.request_timeout_seconds)
    )
    return build("sheets", "v4", http=http, cache_discovery=False)


class SheetsClient:
    def __init__(self, settings: Settings, source: str = "hpmp", service_factory=build_service):
        self.settings = settings
        self.source = source
        self.spreadsheet_id, self.credentials = settings.source(source)
        self._factory = service_factory
        self._service = None
        self._cache: dict[str, tuple[float, str, object]] = {}
        # httplib2 is not thread-safe, so every API call is serialised.
        self._lock = threading.Lock()

    def _call(self, request, message=READ_ERROR):
        """Run one API request. The caller must hold the lock."""
        try:
            if self._service is None:
                self._service = self._factory(self.credentials, self.settings)
            return request(self._service.spreadsheets()).execute()
        except Exception as exc:
            log.exception("Google Sheets request failed")
            status = getattr(getattr(exc, "resp", None), "status", None)
            if status == 400 and "Office file" in str(exc):
                raise SheetsError(OFFICE_FILE) from exc
            raise SheetsError({404: NOT_FOUND, 403: NO_ACCESS}.get(status, message)) from exc

    def _cached(self, key, request, refresh, max_age=None):
        """Return (data, synced_at)."""
        ttl = self.settings.cache_ttl_seconds if max_age is None else max_age
        with self._lock:
            hit = self._cache.get(key)
            if hit and not refresh and time.monotonic() - hit[0] < ttl:
                return hit[2], hit[1]
            data = self._call(request)
            synced_at = datetime.now(timezone.utc).isoformat()
            self._cache[key] = (time.monotonic(), synced_at, data)
            return data, synced_at

    def metadata(self, refresh=False):
        data, synced_at = self._cached(
            "meta",
            lambda s: s.get(
                spreadsheetId=self.spreadsheet_id,
                fields="properties.title,sheets.properties.title",
            ),
            refresh,
        )
        return {
            "title": data["properties"]["title"],
            "worksheets": [s["properties"]["title"] for s in data["sheets"]],
            "synced_at": synced_at,
        }

    def rows(self, worksheet: str, refresh=False, max_age=None):
        data, synced_at = self._cached(
            f"rows:{worksheet}",
            lambda s: s.values().get(
                spreadsheetId=self.spreadsheet_id, range=quote(worksheet),
                valueRenderOption="UNFORMATTED_VALUE",
                dateTimeRenderOption="SERIAL_NUMBER",
            ),
            refresh,
            max_age,
        )
        return data.get("values", []), synced_at

    def append_row(self, worksheet: str, values: list) -> int | None:
        """Add one row below the last row of the table. Returns its row number."""
        row = [sheet_value(v) for v in values]
        with self._lock:
            result = self._call(
                lambda s: s.values().append(
                    spreadsheetId=self.spreadsheet_id, range=quote(worksheet),
                    valueInputOption="RAW", insertDataOption="INSERT_ROWS",
                    body={"values": [row]},
                ),
                WRITE_ERROR,
            )
            self._cache.pop(f"rows:{worksheet}", None)
        found = re.search(r"!\D*(\d+)", (result or {}).get("updates", {}).get("updatedRange", ""))
        return int(found.group(1)) if found else None

    def ensure_tab(self, title: str, headers: list[str], hidden: bool = False) -> bool:
        """Create the tab with a header row if it is missing. Returns True if created."""
        with self._lock:
            meta = self._call(
                lambda s: s.get(spreadsheetId=self.spreadsheet_id,
                                fields="sheets.properties.title"),
                WRITE_ERROR,
            )
            if title in [s["properties"]["title"] for s in meta["sheets"]]:
                return False
            self._call(
                lambda s: s.batchUpdate(
                    spreadsheetId=self.spreadsheet_id,
                    body={"requests": [{"addSheet": {"properties": {"title": title, "hidden": hidden}}}]},
                ),
                WRITE_ERROR,
            )
            self._call(
                lambda s: s.values().update(
                    spreadsheetId=self.spreadsheet_id, range=f"{quote(title)}!A1",
                    valueInputOption="RAW", body={"values": [headers]},
                ),
                WRITE_ERROR,
            )
            self._cache.pop("meta", None)
            return True

    def fill_next_row(self, worksheet: str, header_row: int, key_cols: list[int],
                      number_col: int | None, cells: list) -> int:
        """Fill the first free row below the last row that has data in `key_cols`.

        The tab may hold numbered placeholder rows (only the "No" cell filled), so a
        plain append would land below them. `cells` is a list of (column, kind, value):
        kind "raw" is stored as literal text/number, "date" as a date, "formula" is a
        function of the row number returning a formula built by the application.
        Refuses to touch a row that already has data. Returns the 1-based row number.
        """
        with self._lock:
            data = self._call(
                lambda s: s.values().get(
                    spreadsheetId=self.spreadsheet_id, range=quote(worksheet),
                    valueRenderOption="UNFORMATTED_VALUE", dateTimeRenderOption="SERIAL_NUMBER"),
                WRITE_ERROR,
            ).get("values", [])

            def at(row, col):
                return row[col] if col < len(row) else ""

            last = header_row
            for index in range(header_row + 1, len(data)):
                if any(str(at(data[index], c)).strip() for c in key_cols):
                    last = index
            target = last + 1  # 0-based index of the row to fill
            row_now = data[target] if target < len(data) else []
            written = {col for col, _, _ in cells}
            if any(str(at(row_now, c)).strip() for c in written):
                raise SheetsError(f"Row {target + 1} already has data. Nothing was changed.")
            number = None
            if number_col is not None and not str(at(row_now, number_col)).strip():
                numbers = [at(r, number_col) for r in data[header_row + 1:]]
                numbers = [int(n) for n in numbers if isinstance(n, (int, float)) and not isinstance(n, bool)]
                number = max(numbers, default=0) + 1
            row_number = target + 1

            raw, entered, dates = [], [], []
            for col, kind, value in cells + ([(number_col, "raw", number)] if number else []):
                ref = f"{quote(worksheet)}!{_col_letter(col)}{row_number}"
                if kind == "raw":
                    raw.append({"range": ref, "values": [[sheet_value(value)]]})
                elif kind == "date":
                    entered.append({"range": ref, "values": [[sheet_value(value)]]})
                    dates.append(col)
                elif kind == "formula":
                    entered.append({"range": ref, "values": [[value(row_number)]]})
                else:
                    raise ValueError(kind)
            for option, body in (("RAW", raw), ("USER_ENTERED", entered)):
                if body:
                    self._call(
                        lambda s, option=option, body=body: s.values().batchUpdate(
                            spreadsheetId=self.spreadsheet_id,
                            body={"valueInputOption": option, "data": body}),
                        WRITE_ERROR,
                    )
            if dates:
                self._format_dates(worksheet, row_number, dates)
            self._cache.pop(f"rows:{worksheet}", None)
            return row_number

    def _format_dates(self, worksheet: str, row_number: int, columns: list[int]):
        """Show the date serials as dates. Only the cells just filled are formatted."""
        meta = self._call(
            lambda s: s.get(spreadsheetId=self.spreadsheet_id, fields="sheets.properties(sheetId,title)"),
            WRITE_ERROR,
        )
        sheet_id = next((s["properties"]["sheetId"] for s in meta["sheets"]
                         if s["properties"]["title"] == worksheet), None)
        if sheet_id is None:
            return
        requests = [{"repeatCell": {
            "range": {"sheetId": sheet_id, "startRowIndex": row_number - 1, "endRowIndex": row_number,
                      "startColumnIndex": col, "endColumnIndex": col + 1},
            "cell": {"userEnteredFormat": {"numberFormat": {"type": "DATE", "pattern": "dd/mm/yyyy"}}},
            "fields": "userEnteredFormat.numberFormat",
        }} for col in columns]
        self._call(
            lambda s: s.batchUpdate(spreadsheetId=self.spreadsheet_id, body={"requests": requests}),
            WRITE_ERROR,
        )


def _col_letter(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters
