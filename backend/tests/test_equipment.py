from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import equipment as eq
from app import main
from app.deps import get_alat_client, get_client
from app.main import app
from tests.fakes import FakeClient

CAL_HEAD = ["No", "Nama Alat", "Pemilik", "Tgl Kalibrasi Terakhir", "Masa Berlaku (bulan)",
            "Tgl Jatuh Tempo", "Sisa Hari", "Status"]
TERA_HEAD = ["No", "Jenis Alat UTTP", "Merk/Type/No Seri Alat", "Tgl Tera Terakhir", "Berlaku s.d",
             "Sisa Hari", "Status Tera", "No SK Tera", "Pemilik"]
NOW = date(2026, 12, 23)


def serial(d):
    return (d - date(1899, 12, 30)).days


def test_edate_clamps_month_end():
    assert eq.edate(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert eq.edate(date(2026, 11, 30), 3) == date(2027, 2, 28)
    assert eq.edate(date(2024, 2, 29), 12) == date(2025, 2, 28)


def test_levels_use_thirty_day_window():
    assert [eq.level(x) for x in (-1, 0, 30, 31, None)] == ["bad", "warn", "warn", "ok", "unknown"]


def test_calibration_latest_record_wins_and_incomplete_is_flagged():
    rows = [CAL_HEAD,
            [1, "Pressure Gauge A", "HMPM", serial(date(2025, 1, 10)), 12],
            [2, "pressure  gauge a", "HMPM", serial(date(2026, 12, 1)), 12],   # renewal
            [3, "Thermometer", "HMPM", serial(date(2026, 11, 30)), 1],         # due 30 Dec
            [4, "No Date", "HMPM", None, 12],
            [5]]                                                               # placeholder
    items = {i["name"].lower(): i for i in eq.parse_calibration(rows, NOW)}
    assert len(items) == 3
    gauge = items["pressure  gauge a".replace("  ", " ")]
    assert gauge["due_date"] == "2027-12-01" and gauge["level"] == "ok" and len(gauge["history"]) == 1
    assert items["thermometer"]["level"] == "warn" and items["thermometer"]["days_left"] == 7
    assert items["no date"]["status"] == eq.INCOMPLETE and items["no date"]["level"] == "unknown"


def test_tera_expired_and_sorting():
    rows = [TERA_HEAD,
            [1, "Flow meter", "Brand X 123", None, serial(date(2026, 10, 6))],
            [2, "Tangki", "T-1", None, serial(date(2027, 6, 1))]]
    items = eq.parse_tera(rows, NOW)
    assert [i["status"] for i in items] == ["TERA HABIS", "VALID"]
    assert items[0]["days_left"] < 0


def test_plan_formulas_are_built_by_app_only():
    rows = [CAL_HEAD]
    header, pos = eq.header_positions(rows, eq.MAPPING["calibration"])
    cells = eq.calibration_plan(pos, {"name": "=HYPERLINK(1)", "owner": "", "last_date": NOW, "months": 6})
    raw = {c: v for c, k, v in cells if k == "raw"}
    assert raw[1] == "=HYPERLINK(1)"            # stored RAW -> literal text
    formulas = [v(7) for c, k, v in cells if k == "formula"]
    assert formulas[0] == "=EDATE(D7,E7)" and formulas[1] == "=F7-TODAY()"
    assert formulas[2].startswith('=IF(G7<0,"EXPIRED"')


@pytest.fixture
def env():
    alat = FakeClient(tabs=("Kalibrasi", "Tera Ditmet"))
    alat.data["Kalibrasi"] = [CAL_HEAD, [1, "Old gauge", "HMPM", serial(date(2025, 12, 1)), 12],
                              [2], [3]]  # numbered placeholders
    alat.data["Tera Ditmet"] = [TERA_HEAD]
    hpmp = FakeClient()
    app.dependency_overrides[get_alat_client] = lambda: alat
    app.dependency_overrides[get_client] = lambda: hpmp
    yield alat, hpmp, TestClient(app)


def test_get_summary(env):
    alat, _, http = env
    body = http.get("/api/equipment").json()
    assert body["calibration"]["summary"]["total"] == 1
    assert body["tera"]["items"] == [] and body["tera"]["tab_missing"] is False


def test_post_fills_first_placeholder_not_below_it(env):
    alat, hpmp, http = env
    r = http.post("/api/equipment/calibration",
                  json={"name": "New gauge", "owner": "HMPM", "last_date": "2026-12-01", "months": 12})
    assert r.status_code == 201 and r.json()["row"] == 3        # row 3 = first placeholder
    assert alat.data["Kalibrasi"][2][1] == "New gauge"
    assert any(row[3] == "Kalibrasi" for row in hpmp.data["_AUDIT"][1:])


def test_post_rejects_future_duplicate_and_bad_input(env):
    _, _, http = env
    url = "/api/equipment/calibration"
    ok = {"name": "Old gauge", "last_date": "2025-12-01", "months": 12}
    assert http.post(url, json=ok).status_code == 409
    assert http.post(url, json={**ok, "last_date": "2099-01-01"}).status_code == 422
    assert http.post(url, json={**ok, "months": 0}).status_code == 422
    assert http.post(url, json={**ok, "name": "x"}).status_code == 422
    t = "/api/equipment/tera"
    assert http.post(t, json={"device": "Meter", "tera_date": "2026-05-01", "valid_until": "2026-04-01"}).status_code == 422
    assert http.post(t, json={"device": "Meter", "valid_until": "2027-04-01"}).status_code == 201


def test_viewer_cannot_write(env):
    _, _, http = env
    from app.auth import require_session
    from fastapi import Request

    def viewer(request: Request):
        request.state.user = {"username": "v", "role": "viewer"}
    app.dependency_overrides[require_session] = viewer
    r = http.post("/api/equipment/tera", json={"device": "Meter", "valid_until": "2027-04-01"})
    assert r.status_code == 403
    assert http.get("/api/equipment").status_code == 200


def test_missing_tab_is_created_on_first_write():
    alat = FakeClient(tabs=())
    app.dependency_overrides[get_alat_client] = lambda: alat
    app.dependency_overrides[get_client] = lambda: FakeClient()
    http = TestClient(app)
    assert http.get("/api/equipment").json()["tera"]["tab_missing"] is True
    r = http.post("/api/equipment/tera", json={"kind": "Flow", "device": "Meter", "valid_until": "2027-04-01"})
    assert r.status_code == 201 and r.json()["row"] == 2


def test_new_record_becomes_current_after_renewal(env):
    _, _, http = env
    http.post("/api/equipment/calibration", json={"name": "Old gauge", "last_date": "2026-12-01", "months": 6})
    item = http.get("/api/equipment").json()["calibration"]["items"][0]
    assert item["due_date"] == "2027-06-01" and len(item["history"]) == 1
