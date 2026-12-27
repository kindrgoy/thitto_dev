"""Turn raw sheet rows into clean records and dashboard figures."""
import re
import tomllib
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from app.sheets import SheetsError

MAPPING = tomllib.loads((Path(__file__).parent / "mapping.toml").read_text(encoding="utf-8"))


def text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return " ".join(str(value).split())


def money(value) -> float | None:
    """Accept numbers, 'Rp13.000.000,00' and 'Rp25,994,150'. Unknown -> None, never 0."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    raw = re.sub(r"(?i)rp|\s", "", text(value))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", raw):
        return float(raw.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", raw):
        return float(raw.replace(",", ""))
    if re.fullmatch(r"\d+", raw):
        return float(raw)
    return None


def sheet_date(value) -> date | None:
    """Accept Sheets serial numbers and day-first text."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return date(1899, 12, 30) + timedelta(days=int(value)) if 30000 < value < 80000 else None
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(text(value), fmt).date()
        except ValueError:
            pass
    return None


def checkbox(value) -> bool | None:
    return {"TRUE": True, "FALSE": False}.get(text(value).upper())


def client_name(value) -> str:
    key = re.sub(r"^PT\.?\s+", "", text(value).upper())
    return MAPPING["client_aliases"].get(key, key) or "(TANPA KLIEN)"


def table(rows, headers: dict, required: list[str], tab: str, key: str = "job"):
    """Find the header row by name and yield one dict per data row.

    Rows whose `key` column is empty are skipped (numbered placeholders, totals)."""
    wanted = {key: text(name).lower() for key, name in headers.items()}
    for index, row in enumerate(rows):
        cells = [text(cell).lower() for cell in row]
        if all(wanted[key] in cells for key in required):
            positions = {k: cells.index(v) for k, v in wanted.items() if v in cells}
            for data in rows[index + 1:]:
                record = {k: data[i] if i < len(data) else None for k, i in positions.items()}
                # Skips numbered placeholders, sub-headers and total rows.
                if text(record.get(key)):
                    yield record
            return
    raise SheetsError(f"Expected column headers were not found in '{tab}'.")


def parse_jobs(rows) -> list[dict]:
    spec = MAPPING["jobs"]
    headers = spec["columns"] | {f"doc:{k}": v for k, v in spec["documents"].items()}
    jobs = []
    for r in table(rows, headers, spec["required"], spec["tab"]):
        reported = sheet_date(r.get("report_date"))
        jobs.append({
            "job": text(r.get("job")),
            "client": client_name(r.get("client")),
            "contract_no": text(r.get("contract_no")),
            "order_no": text(r.get("order_no")),
            "job_date": (sheet_date(r.get("job_date")).isoformat()
                         if sheet_date(r.get("job_date")) else text(r.get("job_date"))),
            "value": money(r.get("value")),
            "report_no": text(r.get("report_no")),
            "report_date": reported.isoformat() if reported else None,
            "month": reported.strftime("%Y-%m") if reported else None,
            "notes": text(r.get("notes")),
            "documents": {k: checkbox(r.get(f"doc:{k}")) for k in spec["documents"]},
        })
    return jobs


def parse_invoices(rows, group: str, tab: str) -> list[dict]:
    columns = MAPPING["invoice_columns"]
    return [{
        "group": group,
        "client": client_name(r.get("client")),
        "job": text(r.get("job")),
        "order_no": text(r.get("order_no")),
        "fee": money(r.get("fee")),
        "status": text(r.get("status")) or "(Tanpa status)",
        "notes": text(r.get("notes")),
    } for r in table(rows, columns, ["client", "job", "fee"], tab)]


def build_dashboard(jobs: list[dict], invoices: list[dict]) -> dict:
    monthly = defaultdict(lambda: {"jobs": 0, "value": 0.0})
    clients = defaultdict(lambda: {"jobs": 0, "value": 0.0})
    for job in jobs:
        for bucket in filter(None, (job["month"] and monthly[job["month"]], clients[job["client"]])):
            bucket["jobs"] += 1
            bucket["value"] += job["value"] or 0

    documents = []
    for name in MAPPING["jobs"]["documents"]:
        states = Counter(job["documents"][name] for job in jobs)
        documents.append({"document": name, "done": states[True],
                          "not_done": states[False], "unknown": states[None]})

    statuses = defaultdict(lambda: {"count": 0, "fee": 0.0})
    for inv in invoices:
        bucket = statuses[(inv["group"], inv["status"])]
        bucket["count"] += 1
        bucket["fee"] += inv["fee"] or 0

    orders = Counter(n for job in jobs for n in re.findall(r"420\d{9,}", job["order_no"]))
    with_value = sum(job["value"] is not None for job in jobs)
    return {
        "kpis": {
            "jobs": len(jobs),
            "job_value": sum(job["value"] or 0 for job in jobs),
            "jobs_with_value": with_value,
            "value_coverage_pct": round(100 * with_value / len(jobs), 1) if jobs else 0,
            "invoice_items": len(invoices),
            "invoice_fee": sum(inv["fee"] or 0 for inv in invoices),
        },
        "monthly": [{"month": k, **v} for k, v in sorted(monthly.items())],
        "jobs_without_report_date": sum(job["month"] is None for job in jobs),
        "clients": sorted(({"client": k, **v} for k, v in clients.items()),
                          key=lambda c: (-c["value"], -c["jobs"])),
        "documents": documents,
        "invoice_status": [{"group": g, "status": s, **v} for (g, s), v in sorted(statuses.items())],
        "repeated_order_numbers": sorted(n for n, count in orders.items() if count > 1),
    }
