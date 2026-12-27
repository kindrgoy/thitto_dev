from unittest.mock import MagicMock

import pytest

from app.config import Settings
from app.sheets import SheetsClient


def settings(**extra):
    return Settings(_env_file=None, spreadsheet_id_hpmp="h" * 30,
                    google_application_credentials_hpmp="hpmp.json", **extra)


def test_alat_uses_its_own_key_when_given():
    s = settings(spreadsheet_id_alat="a" * 30, google_application_credentials_alat="alat.json")
    assert s.source("alat") == ("a" * 30, s.google_application_credentials_alat)
    assert str(s.source("hpmp")[1]) == "hpmp.json"


def test_alat_falls_back_to_the_hpmp_key():
    s = settings(spreadsheet_id_alat="a" * 30)
    assert str(s.source("alat")[1]) == "hpmp.json"


def test_unconfigured_or_unknown_source_is_an_error():
    with pytest.raises(ValueError, match="alat"):
        settings().source("alat")
    with pytest.raises(ValueError):
        settings().source("other")


def test_each_client_talks_to_its_own_spreadsheet():
    s = settings(spreadsheet_id_alat="a" * 30)
    seen = {}
    for name in ("hpmp", "alat"):
        service = MagicMock()
        service.spreadsheets.return_value.values.return_value.append.return_value.execute.return_value = {}
        SheetsClient(s, name, service_factory=lambda *_: service).append_row("T", ["x"])
        seen[name] = service.spreadsheets.return_value.values.return_value.append.call_args.kwargs["spreadsheetId"]
    assert seen == {"hpmp": "h" * 30, "alat": "a" * 30}
