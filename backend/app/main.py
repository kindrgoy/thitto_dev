import re
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.auth import require_session, router as auth_router
from app.config import ROOT
from app.deps import get_client
from app.equipment_api import router as equipment_router
from app.processing import MAPPING, build_dashboard, parse_invoices, parse_jobs
from app.sheets import SheetsClient, SheetsError

# Interactive docs are off so nothing is reachable without logging in.
app = FastAPI(title="HMPM Sheets Dashboard", dependencies=[Depends(require_session)],
              docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(auth_router)
app.include_router(equipment_router)


@app.exception_handler(SheetsError)
def sheets_error(_, exc: SheetsError):
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.get("/api/health")
def health():
    """Used by the hosting platform. Never touches Google."""
    return {"status": "ok"}


@app.get("/api/worksheets")
def worksheets(refresh: bool = False, client: SheetsClient = Depends(get_client)):
    return client.metadata(refresh)


@app.get("/api/worksheets/{name:path}/sample")
def sample(
    name: str,
    limit: int = Query(10, ge=1, le=100),
    refresh: bool = False,
    client: SheetsClient = Depends(get_client),
):
    if name not in client.metadata()["worksheets"]:
        raise HTTPException(404, "Worksheet not found")
    rows, synced_at = client.rows(name, refresh)
    return {"worksheet": name, "total_rows": len(rows), "rows": rows[:limit], "synced_at": synced_at}


def load_jobs(client: SheetsClient, refresh: bool):
    rows, synced_at = client.rows(MAPPING["jobs"]["tab"], refresh)
    return parse_jobs(rows), synced_at


@app.get("/api/dashboard")
def dashboard(
    client_name: str | None = Query(None, alias="client", max_length=200),
    refresh: bool = False,
    client: SheetsClient = Depends(get_client),
):
    jobs, synced_at = load_jobs(client, refresh)
    invoices = []
    for source in MAPPING["invoices"]:
        rows, _ = client.rows(source["tab"], refresh)
        invoices += parse_invoices(rows, source["group"], source["tab"])
    # Report numbers are looked up from the job register by order number.
    reports = {}
    for job in jobs:
        for number in re.findall(r"420\d{9,}", job["order_no"]):
            if job["report_no"]:
                reports.setdefault(number, []).append(job["report_no"])
    for inv in invoices:
        found = [r for n in re.findall(r"420\d{9,}", inv["order_no"]) for r in reports.get(n, [])]
        inv["report_no"] = ", ".join(dict.fromkeys(found))
    options = sorted({item["client"] for item in jobs + invoices})
    if client_name:
        jobs = [j for j in jobs if j["client"] == client_name]
        invoices = [i for i in invoices if i["client"] == client_name]
    return {**build_dashboard(jobs, invoices), "invoices": invoices, "jobs": jobs,
            "client_options": options, "synced_at": synced_at}


@app.get("/api/jobs")
def jobs_list(
    search: str = Query("", max_length=100),
    client_name: str | None = Query(None, alias="client", max_length=200),
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
    sort: Literal["job", "client", "value", "report_date"] = "report_date",
    order: Literal["asc", "desc"] = "desc",
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    refresh: bool = False,
    client: SheetsClient = Depends(get_client),
):
    jobs, synced_at = load_jobs(client, refresh)
    needle = search.strip().lower()
    jobs = [
        j for j in jobs
        if (not client_name or j["client"] == client_name)
        and (not month or j["month"] == month)
        and (not needle or needle in " ".join(
            j[k] for k in ("job", "client", "order_no", "report_no", "contract_no")).lower())
    ]
    # Empty values always go last, in both directions.
    filled = sorted((j for j in jobs if j[sort] not in (None, "")),
                    key=lambda j: j[sort], reverse=order == "desc")
    jobs = filled + [j for j in jobs if j[sort] in (None, "")]
    start = (page - 1) * page_size
    return {"total": len(jobs), "page": page, "page_size": page_size,
            "items": jobs[start:start + page_size], "synced_at": synced_at}


# In production one server delivers both the API and the built frontend.
DIST = ROOT / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
