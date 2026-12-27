import pytest
from fastapi.testclient import TestClient

from app.main import app, get_client
from app.processing import MAPPING, client_name, money, sheet_date

JOBS = [
    [], [],
    ["", "No ", "Pekerjaan", "Client", "SPK", "No Order", "Tanggal Pekerjaan", "Nilai Pekerjaan",
     "No Report", "Tgl Report", "FINAL REPORT"],
    ["", 1, "Survey A", "PT SHA Solo", "", 42010226000001, "text date", 13000000, "R1", 45931, True],
    ["", 2, "Survey B", "PT SHA SOLO ", "", "M 42010226000001", "", "", "R2", "2/1/26", False],
    ["", 3, "Survey C", "PT PLN UP 3 KUDUS", "", "", "", "Rp5.000.000,00"],
    ["", 4],
]
INVOICES = [
    ["TITLE"],
    ["No", "Pelanggan", "Pekerjaan", "No Order", "Fee Exclude", "Status"],
    [],
    [1, "PLN UIK DWIPANTARA", "Survey", 42010226000002, "Rp25,994,150", "BA"],
    ["", "", "", "", "Rp25,994,150"],
]


class FakeClient:
    def rows(self, tab, refresh=False):
        return (JOBS if tab == MAPPING["jobs"]["tab"] else INVOICES), "now"


@pytest.fixture
def api():
    app.dependency_overrides[get_client] = FakeClient
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_parsers():
    assert money("Rp13.000.000,00") == 13_000_000
    assert money("Rp25,994,150") == 25_994_150
    assert money("") is None and money("n/a") is None
    assert sheet_date(45931).isoformat() == "2025-10-01"
    assert sheet_date("November") is None
    assert client_name("PT. PLN INDONESIA POWER UBP SMG") == "PLN INDONESIA POWER"


def test_dashboard(api):
    body = api.get("/api/dashboard").json()
    assert body["kpis"]["jobs"] == 3
    assert body["kpis"]["job_value"] == 18_000_000
    assert body["kpis"]["value_coverage_pct"] == 66.7
    assert body["kpis"]["invoice_fee"] == 2 * 25_994_150  # one row in each tab
    assert body["documents"][0] == {"document": "Final report", "done": 1, "not_done": 1, "unknown": 1}
    assert body["repeated_order_numbers"] == ["42010226000001"]
    assert body["jobs_without_report_date"] == 1


def test_client_filter(api):
    body = api.get("/api/dashboard", params={"client": "SHA SOLO"}).json()
    assert body["kpis"]["jobs"] == 2 and body["invoices"] == []
    assert len(body["client_options"]) == 3


def test_jobs_search_sort_page(api):
    body = api.get("/api/jobs?sort=value&order=asc&page_size=2").json()
    assert body["total"] == 3 and [j["job"] for j in body["items"]] == ["Survey C", "Survey A"]
    assert api.get("/api/jobs?search=kudus").json()["total"] == 1
    assert api.get("/api/jobs?month=2026-01").json()["total"] == 1
    assert api.get("/api/jobs?sort=bad").status_code == 422


def test_missing_headers_is_clear_error(api, monkeypatch):
    monkeypatch.setattr(FakeClient, "rows", lambda *a, **k: ([["x"]], "now"))
    response = api.get("/api/dashboard")
    assert response.status_code == 502 and "headers" in response.json()["detail"]


def test_invoices_get_report_numbers(api, monkeypatch):
    invoices = [INVOICES[1], [1, "SHA SOLO", "Survey", 42010226000001, 5, "BA"]]
    monkeypatch.setattr(FakeClient, "rows",
                        lambda self, tab, refresh=False: (JOBS if tab == MAPPING["jobs"]["tab"] else invoices, "now"))
    body = api.get("/api/dashboard").json()
    assert body["invoices"][0]["report_no"] == "R1, R2"
    assert len(body["jobs"]) == 3
