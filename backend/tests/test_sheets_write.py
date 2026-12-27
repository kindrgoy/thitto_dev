from datetime import date
from unittest.mock import MagicMock

import pytest

from app.config import Settings
from app.sheets import SheetsClient, SheetsError, sheet_value


def make():
    service = MagicMock()
    settings = Settings(_env_file=None, spreadsheet_id_hpmp="x" * 30, google_application_credentials_hpmp="unused.json")
    return SheetsClient(settings, service_factory=lambda *_: service), service.spreadsheets.return_value


def test_append_is_raw_literal_and_drops_cache():
    client, sheets = make()
    values = sheets.values.return_value
    values.get.return_value.execute.return_value = {"values": [["h"]]}
    values.append.return_value.execute.return_value = {"updates": {"updatedRange": "'Tab'!A5:D5"}}
    client.rows("Tab")
    assert client.append_row("Tab", ["=1+1", date(2025, 10, 1), 5, None]) == 5
    kwargs = values.append.call_args.kwargs
    assert kwargs["valueInputOption"] == "RAW" and kwargs["insertDataOption"] == "INSERT_ROWS"
    assert kwargs["body"] == {"values": [["=1+1", 45931, 5, ""]]}
    client.rows("Tab")
    assert values.get.call_count == 2


def test_sheet_value_cleaning():
    assert sheet_value("  a\x00b\x07c ") == "abc"
    assert len(sheet_value("x" * 5000)) == 2000
    assert sheet_value(True) is True
    with pytest.raises(ValueError):
        sheet_value(float("nan"))


def test_ensure_tab_creates_hidden_tab_once():
    client, sheets = make()
    sheets.get.return_value.execute.return_value = {"sheets": [{"properties": {"title": "A"}}]}
    assert client.ensure_tab("_USERS", ["a", "b"], hidden=True) is True
    added = sheets.batchUpdate.call_args.kwargs["body"]["requests"][0]["addSheet"]["properties"]
    assert added == {"title": "_USERS", "hidden": True}
    update = sheets.values.return_value.update.call_args.kwargs
    assert update["range"] == "'_USERS'!A1" and update["body"] == {"values": [["a", "b"]]}

    sheets.get.return_value.execute.return_value = {"sheets": [{"properties": {"title": "_USERS"}}]}
    sheets.batchUpdate.reset_mock()
    assert client.ensure_tab("_USERS", ["a", "b"]) is False
    sheets.batchUpdate.assert_not_called()


def test_write_failure_hides_details():
    client, sheets = make()
    sheets.values.return_value.append.return_value.execute.side_effect = RuntimeError("secret detail")
    with pytest.raises(SheetsError) as error:
        client.append_row("Tab", ["x"])
    assert "secret" not in str(error.value) and "Editor" in str(error.value)


@pytest.mark.parametrize("status,words", [(404, "ID"), (403, "Editor")])
def test_http_errors_get_specific_messages(status, words):
    from types import SimpleNamespace
    client, sheets = make()
    error = RuntimeError("secret detail")
    error.resp = SimpleNamespace(status=status)
    sheets.get.return_value.execute.side_effect = error
    with pytest.raises(SheetsError) as raised:
        client.metadata()
    assert words in str(raised.value) and "secret" not in str(raised.value)


def test_excel_file_gets_a_clear_message():
    from types import SimpleNamespace
    client, sheets = make()
    error = RuntimeError("The document must not be an Office file")
    error.resp = SimpleNamespace(status=400)
    sheets.get.return_value.execute.side_effect = error
    with pytest.raises(SheetsError, match="Save as Google Sheets"):
        client.metadata()


def test_fill_next_row_skips_placeholders_and_writes_raw_then_formulas():
    client, sheets = make()
    values = sheets.values.return_value
    values.get.return_value.execute.return_value = {"values": [
        ["No", "Nama", "Tgl"], [1, "A", 46000], [2], [3]]}
    sheets.get.return_value.execute.return_value = {"sheets": [{"properties": {"sheetId": 7, "title": "T"}}]}
    row = client.fill_next_row("T", 0, [1, 2], 0, [
        (1, "raw", "=1+1"), (2, "date", date(2026, 12, 1)), (3, "formula", lambda r: f"=C{r}+1")])
    assert row == 3
    calls = values.batchUpdate.call_args_list
    raw = calls[0].kwargs["body"]
    assert raw["valueInputOption"] == "RAW"
    written = {d["range"]: d["values"] for d in raw["data"]}
    assert written == {"'T'!B3": [["=1+1"]]}  # placeholder keeps its own No
    entered = calls[1].kwargs["body"]
    assert entered["valueInputOption"] == "USER_ENTERED"
    assert [d["values"][0][0] for d in entered["data"]] == [46357, "=C3+1"]
    fmt = sheets.batchUpdate.call_args.kwargs["body"]["requests"][0]["repeatCell"]
    assert fmt["range"]["startRowIndex"] == 2 and fmt["range"]["startColumnIndex"] == 2


def test_fill_next_row_refuses_existing_data():
    client, sheets = make()
    sheets.values.return_value.get.return_value.execute.return_value = {"values": [
        ["No", "Nama"], [1, "A"], [2, "", "stray"]]}
    with pytest.raises(SheetsError):
        client.fill_next_row("T", 0, [1], 0, [(2, "raw", "x")])
    sheets.values.return_value.batchUpdate.assert_not_called()
