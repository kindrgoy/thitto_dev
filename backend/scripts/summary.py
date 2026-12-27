"""Run: uv run python -m scripts.summary"""
from app.config import get_settings
from app.main import dashboard
from app.sheets import SheetsClient

data = dashboard(client_name=None, refresh=True, client=SheetsClient(get_settings()))
for key, value in data["kpis"].items():
    print(f"{key:20} {value:,.0f}")
for group in ("PLN", "Retail"):
    print(f"{group} invoice fee: {sum(i['fee'] or 0 for i in data['invoices'] if i['group'] == group):,.0f}")
print("clients:", ", ".join(c["client"] for c in data["clients"]))
print("repeated order numbers:", data["repeated_order_numbers"])
