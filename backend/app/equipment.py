"""Calibration and Tera Ditmet: parsing, due-date status and the plan for new rows."""
import re
from calendar import monthrange
from datetime import date, datetime, timedelta, timezone

from app.processing import MAPPING, sheet_date, table, text
from app.sheets import SheetsError, _col_letter as col_letter

WARN_DAYS = MAPPING["equipment"]["warn_days"]
JAKARTA = timezone(timedelta(hours=7))  # fixed offset: no tz database needed on Windows

# status label -> level used by the UI (ok / warn / bad / unknown)
CALIBRATION_LABELS = {"bad": "EXPIRED", "warn": "SEGERA KALIBRASI", "ok": "AMAN"}
TERA_LABELS = {"bad": "TERA HABIS", "warn": "AJUKAN TERA ULANG", "ok": "VALID"}
INCOMPLETE = "DATA TIDAK LENGKAP"


def today() -> date:
    return datetime.now(JAKARTA).date()


def edate(start: date, months: int) -> date:
    """Same as Sheets EDATE: add months, clamping to the end of a shorter month."""
    index = start.year * 12 + start.month - 1 + months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(start.day, monthrange(year, month + 1)[1]))


def level(days_left: int | None) -> str:
    if days_left is None:
        return "unknown"
    if days_left < 0:
        return "bad"
    return "warn" if days_left <= WARN_DAYS else "ok"


def norm(value) -> str:
    return re.sub(r"\s+", " ", text(value)).strip().lower()


def whole(value) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value) if float(value).is_integer() else None
    raw = text(value)
    return int(raw) if raw.isdigit() else None


def _record(base: dict, due: date | None, labels: dict, now: date) -> dict:
    days = (due - now).days if due else None
    lvl = level(days)
    base.update(
        due_date=due.isoformat() if due else None,
        days_left=days,
        level=lvl,
        status=labels.get(lvl, INCOMPLETE),
    )
    return base


def _latest(records: list[dict], key) -> list[dict]:
    """One current record per instrument. Older records stay in `history`."""
    groups: dict[str, list[dict]] = {}
    for rec in records:
        groups.setdefault(key(rec), []).append(rec)
    out = []
    for items in groups.values():
        items.sort(key=lambda r: (r["due_date"] or "", r["row_order"]))
        current = dict(items[-1])
        current["history"] = [
            {"date": r["last_date"] if "last_date" in r else r["tera_date"], "due_date": r["due_date"]}
            for r in items[:-1]
        ]
        out.append(current)
    out.sort(key=lambda r: (r["days_left"] is None, r["days_left"] if r["days_left"] is not None else 0))
    return out


def parse_calibration(rows, now: date | None = None) -> list[dict]:
    now = now or today()
    spec = MAPPING["calibration"]
    records = []
    for order, r in enumerate(table(rows, spec["columns"], spec["required"], spec["tab"], key="name")):
        last = sheet_date(r.get("last_date"))
        months = whole(r.get("months"))
        due = edate(last, months) if last and months and months > 0 else None
        records.append(_record({
            "name": text(r.get("name")), "owner": text(r.get("owner")),
            "last_date": last.isoformat() if last else None, "months": months,
            "row_order": order,
        }, due, CALIBRATION_LABELS, now))
    return _latest(records, lambda r: norm(r["name"]))


def parse_tera(rows, now: date | None = None) -> list[dict]:
    now = now or today()
    spec = MAPPING["tera"]
    records = []
    for order, r in enumerate(table(rows, spec["columns"], spec["required"], spec["tab"], key="device")):
        done = sheet_date(r.get("tera_date"))
        due = sheet_date(r.get("valid_until"))
        records.append(_record({
            "kind": text(r.get("kind")), "device": text(r.get("device")),
            "tera_date": done.isoformat() if done else None,
            "sk_number": text(r.get("sk_number")), "owner": text(r.get("owner")),
            "row_order": order,
        }, due, TERA_LABELS, now))
    return _latest(records, lambda r: norm(r["kind"]) + "|" + norm(r["device"]))


def summarise(items: list[dict]) -> dict:
    counts = {"bad": 0, "warn": 0, "ok": 0, "unknown": 0}
    for item in items:
        counts[item["level"]] += 1
    return {"total": len(items), **counts}


def header_positions(rows, spec) -> tuple[int, dict[str, int]]:
    """(0-based header row, {field: 0-based column}) found by header names."""
    wanted = {k: text(v).lower() for k, v in spec["columns"].items()}
    for index, row in enumerate(rows):
        cells = [text(c).lower() for c in row]
        if all(wanted[k] in cells for k in spec["required"]):
            return index, {k: cells.index(v) for k, v in wanted.items() if v in cells}
    raise SheetsError(f"Expected column headers were not found in '{spec['tab']}'.")


def calibration_plan(positions: dict, data: dict) -> list:
    """Cells to write for one new calibration row. Formulas are built here, never from input."""
    p = positions
    cells = [
        (p["name"], "raw", data["name"]),
        (p["last_date"], "date", data["last_date"]),
        (p["months"], "raw", data["months"]),
    ]
    if data.get("owner") and "owner" in p:
        cells.append((p["owner"], "raw", data["owner"]))
    if {"last_date", "months", "due_date"} <= p.keys():
        a, b = col_letter(p["last_date"]), col_letter(p["months"])
        cells.append((p["due_date"], "formula", lambda r: f"=EDATE({a}{r},{b}{r})"))
        if "days_left" in p:
            c = col_letter(p["due_date"])
            cells.append((p["days_left"], "formula", lambda r: f"={c}{r}-TODAY()"))
            if "status" in p:
                d = col_letter(p["days_left"])
                cells.append((p["status"], "formula", lambda r: (
                    f'=IF({d}{r}<0,"{CALIBRATION_LABELS["bad"]}",'
                    f'IF({d}{r}<={WARN_DAYS},"{CALIBRATION_LABELS["warn"]}","{CALIBRATION_LABELS["ok"]}"))')))
    return cells


def tera_plan(positions: dict, data: dict) -> list:
    p = positions
    cells = [
        (p["device"], "raw", data["device"]),
        (p["valid_until"], "date", data["valid_until"]),
    ]
    for field in ("kind", "sk_number", "owner"):
        if data.get(field) and field in p:
            cells.append((p[field], "raw", data[field]))
    if data.get("tera_date") and "tera_date" in p:
        cells.append((p["tera_date"], "date", data["tera_date"]))
    if "days_left" in p:
        c = col_letter(p["valid_until"])
        cells.append((p["days_left"], "formula", lambda r: f"={c}{r}-TODAY()"))
        if "status" in p:
            d = col_letter(p["days_left"])
            cells.append((p["status"], "formula", lambda r: (
                f'=IF({d}{r}<0,"{TERA_LABELS["bad"]}",'
                f'IF({d}{r}<={WARN_DAYS},"{TERA_LABELS["warn"]}","{TERA_LABELS["ok"]}"))')))
    return cells
