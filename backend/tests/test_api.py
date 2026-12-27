from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app, get_client
from app.sheets import SheetsClient


@pytest.fixture
def service():
    mock = MagicMock()
    sheets = mock.spreadsheets.return_value
    sheets.get.return_value.execute.return_value = {
        "properties": {"title": "Test"},
        "sheets": [{"properties": {"title": "A / B's"}}],
    }
    sheets.values.return_value.get.return_value.execute.return_value = {"values": [["h"], ["1"], ["2"]]}
    return mock


@pytest.fixture
def api(service):
    settings = Settings(_env_file=None, spreadsheet_id_hpmp="x" * 30, google_application_credentials_hpmp="unused.json")
    client = SheetsClient(settings, service_factory=lambda *_: service)
    app.dependency_overrides[get_client] = lambda: client
    yield TestClient(app)
    app.dependency_overrides.clear()


def values_get(service):
    return service.spreadsheets.return_value.values.return_value.get


def test_lists_worksheets(api):
    assert api.get("/api/worksheets").json()["worksheets"] == ["A / B's"]


def test_sample_handles_special_names_and_limit(api, service):
    body = api.get("/api/worksheets/A%20%2F%20B's/sample?limit=2").json()
    assert body["total_rows"] == 3 and len(body["rows"]) == 2
    assert values_get(service).call_args.kwargs["range"] == "'A / B''s'"


def test_cache_and_refresh(api, service):
    url = "/api/worksheets/A%20%2F%20B's/sample"
    api.get(url)
    api.get(url)
    assert values_get(service).call_count == 1
    api.get(url + "?refresh=true")
    assert values_get(service).call_count == 2


def test_unknown_worksheet_and_bad_limit(api):
    assert api.get("/api/worksheets/nope/sample").status_code == 404
    assert api.get("/api/worksheets/nope/sample?limit=0").status_code == 422


def test_google_errors_are_hidden(api, service):
    service.spreadsheets.return_value.get.return_value.execute.side_effect = RuntimeError("secret detail")
    response = api.get("/api/worksheets")
    assert response.status_code == 502
    assert "secret" not in response.text
