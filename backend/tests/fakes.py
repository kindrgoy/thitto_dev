from datetime import date, datetime, timezone


class FakeClient:
    """In-memory stand-in for SheetsClient."""

    def __init__(self, users=None, tabs=("_USERS",)):
        self.tabs = list(tabs)
        self.data = {"_USERS": users or []}
        self._cache = {}

    def metadata(self, refresh=False):
        return {"title": "Test", "worksheets": self.tabs, "synced_at": "now"}

    def rows(self, tab, refresh=False, max_age=None):
        return self.data.get(tab, []), datetime.now(timezone.utc).isoformat()

    def ensure_tab(self, title, headers, hidden=False):
        if title in self.tabs:
            return False
        self.tabs.append(title)
        self.data[title] = [headers]
        self.hidden = getattr(self, "hidden", []) + ([title] if hidden else [])
        return True

    def append_row(self, tab, values):
        self.data.setdefault(tab, []).append(list(values))
        return len(self.data[tab])

    def fill_next_row(self, tab, header_row, key_cols, number_col, cells):
        """Same placement rule as SheetsClient: first free row below the last data row."""
        rows = self.data[tab]
        last = header_row
        for i in range(header_row + 1, len(rows)):
            if any(str(rows[i][c]).strip() if c < len(rows[i]) else "" for c in key_cols):
                last = i
        target = last + 1
        while len(rows) <= target:
            rows.append([])
        row = rows[target]
        width = max([c for c, _, _ in cells] + [number_col or 0]) + 1
        row.extend([""] * (width - len(row)))
        if number_col is not None and row[number_col] == "":
            row[number_col] = len(rows) - 1
        for col, kind, value in cells:
            if kind == "date":
                value = (value - date(1899, 12, 30)).days  # the real sheet returns serial numbers
            row[col] = value(target + 1) if kind == "formula" else value
        self.filled = getattr(self, "filled", []) + [(tab, target + 1, cells)]
        return target + 1
