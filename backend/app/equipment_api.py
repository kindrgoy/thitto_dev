"""/api/equipment: read calibration and Tera Ditmet, and add new records."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from app import audit
from app.deps import get_alat_client, get_client
from app.equipment import (calibration_plan, header_positions, norm, parse_calibration,
                           parse_tera, summarise, tera_plan, today)
from app.auth import require_role
from app.processing import MAPPING
from app.sheets import SheetsClient

router = APIRouter(prefix="/api/equipment")
writer = Depends(require_role("editor", "admin"))


def clean(value: str) -> str:
    return " ".join(value.split())


class Calibration(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    owner: str = Field("", max_length=200)
    last_date: date
    months: int = Field(ge=1, le=120)

    @field_validator("name", "owner")
    @classmethod
    def _clean(cls, v):
        return clean(v)


class Tera(BaseModel):
    kind: str = Field("", max_length=200)
    device: str = Field(min_length=2, max_length=300)
    tera_date: date | None = None
    valid_until: date
    sk_number: str = Field("", max_length=200)
    owner: str = Field("", max_length=200)

    @field_validator("kind", "device", "sk_number", "owner")
    @classmethod
    def _clean(cls, v):
        return clean(v)


def _tab_rows(alat: SheetsClient, tab: str, refresh: bool = False):
    if tab not in alat.metadata(refresh)["worksheets"]:
        return None, None
    return alat.rows(tab, refresh)


@router.get("")
def equipment(refresh: bool = False, alat: SheetsClient = Depends(get_alat_client)):
    out = {"warn_days": MAPPING["equipment"]["warn_days"], "today": today().isoformat()}
    for key, parse in (("calibration", parse_calibration), ("tera", parse_tera)):
        rows, synced_at = _tab_rows(alat, MAPPING[key]["tab"], refresh)
        items = parse(rows) if rows is not None else []
        out[key] = {"tab_missing": rows is None, "items": items, "summary": summarise(items)}
        out["synced_at"] = synced_at or out.get("synced_at")
    return out


def _save(request: Request, alat: SheetsClient, hpmp: SheetsClient, key: str,
          plan, data: dict, label: str):
    spec = MAPPING[key]
    alat.ensure_tab(spec["tab"], spec["headers"])
    rows, _ = alat.rows(spec["tab"], refresh=True)
    header_row, positions = header_positions(rows, spec)
    row = alat.fill_next_row(
        spec["tab"], header_row,
        key_cols=[positions[f] for f in spec["required"]],
        number_col=positions.get("no"),
        cells=plan(positions, data),
    )
    audit.record(hpmp, request.state.user["username"], "add", spec["tab"], f"row {row}: {label}")
    return {"row": row}


@router.post("/calibration", status_code=201, dependencies=[writer])
def add_calibration(body: Calibration, request: Request,
                    alat: SheetsClient = Depends(get_alat_client), hpmp: SheetsClient = Depends(get_client)):
    if body.last_date > today():
        raise HTTPException(422, "Calibration date cannot be in the future.")
    rows, _ = _tab_rows(alat, MAPPING["calibration"]["tab"], refresh=True)
    if rows is not None:
        for item in parse_calibration(rows):
            if norm(item["name"]) == norm(body.name) and item["last_date"] == body.last_date.isoformat():
                raise HTTPException(409, "This calibration is already recorded.")
    return _save(request, alat, hpmp, "calibration", calibration_plan, body.model_dump(), body.name)


@router.post("/tera", status_code=201, dependencies=[writer])
def add_tera(body: Tera, request: Request,
             alat: SheetsClient = Depends(get_alat_client), hpmp: SheetsClient = Depends(get_client)):
    if body.tera_date and body.tera_date > today():
        raise HTTPException(422, "Tera date cannot be in the future.")
    if body.tera_date and body.valid_until <= body.tera_date:
        raise HTTPException(422, "'Valid until' must be after the Tera date.")
    rows, _ = _tab_rows(alat, MAPPING["tera"]["tab"], refresh=True)
    if rows is not None:
        for item in parse_tera(rows):
            if (norm(item["kind"]), norm(item["device"])) == (norm(body.kind), norm(body.device)) \
                    and item["due_date"] == body.valid_until.isoformat():
                raise HTTPException(409, "This Tera record is already recorded.")
    return _save(request, alat, hpmp, "tera", tera_plan, body.model_dump(), body.device)
