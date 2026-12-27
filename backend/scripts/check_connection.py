"""Run: uv run python -m scripts.check_connection"""
from app.config import get_settings
from app.sheets import SheetsClient

settings = get_settings()
for source in ("hpmp", "alat"):
    try:
        settings.source(source)
    except ValueError as exc:
        print(f"[{source}] skipped: {exc}")
        continue
    client = SheetsClient(settings, source)
    meta = client.metadata()
    print(f"[{source}] Connected: {meta['title']}")
    for name in meta["worksheets"]:
        rows, _ = client.rows(name)
        print(f"  {name}: {len(rows)} rows")
