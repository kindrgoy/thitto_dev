from functools import lru_cache

from fastapi import HTTPException

from app.config import get_settings
from app.sheets import SheetsClient


@lru_cache
def get_client() -> SheetsClient:
    """HPMP spreadsheet: jobs, invoices, accounts and the audit log."""
    return SheetsClient(get_settings(), "hpmp")


@lru_cache
def _alat() -> SheetsClient:
    return SheetsClient(get_settings(), "alat")


def get_alat_client() -> SheetsClient:
    """Equipment spreadsheet: calibration and Tera Ditmet."""
    try:
        return _alat()
    except ValueError:
        raise HTTPException(503, "The equipment spreadsheet is not configured (SPREADSHEET_ID_ALAT).")
