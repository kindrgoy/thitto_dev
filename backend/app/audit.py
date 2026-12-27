"""Who changed what: one row per write, kept in the hidden _AUDIT tab."""
import logging
from datetime import datetime, timezone

from app.sheets import SheetsError

AUDIT_TAB = "_AUDIT"
HEADERS = ["time_utc", "user", "action", "tab", "detail"]
log = logging.getLogger(__name__)


def record(client, user: str, action: str, tab: str, detail: str = "") -> bool:
    """Append an audit row. Never raises: returns False if it could not be written."""
    try:
        if not getattr(client, "_audit_ready", False):
            client.ensure_tab(AUDIT_TAB, HEADERS, hidden=True)
            client._audit_ready = True
        client.append_row(AUDIT_TAB, [
            datetime.now(timezone.utc).isoformat(timespec="seconds"), user, action, tab, detail,
        ])
        return True
    except SheetsError:
        log.error("Audit record failed for %s %s", user, action)
        return False
