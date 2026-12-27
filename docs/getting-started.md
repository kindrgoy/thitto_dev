# Getting started

Run the dashboard on your own computer.

## Requirements
- [uv](https://docs.astral.sh/uv/) (installs Python 3.11+ if needed)
- [Node.js](https://nodejs.org) LTS (20.19+ or 22.12+)
- A Google account that owns, or can share, the spreadsheet

## 1. Give the app read access to the sheet
1. In [Google Cloud Console](https://console.cloud.google.com), create a project and enable **Google Sheets API**.
2. Go to **IAM & Admin > Service Accounts > Create service account** (no roles needed).
3. Open it, then **Keys > Add key > Create new key > JSON**. Store the file **outside** this repository (see *Where to keep the key* below).
4. In the spreadsheet, click **Share** and add the service account's email as **Editor**, for **each** spreadsheet (HPMP and equipment). The app only appends rows and creates its own tabs; it never edits or deletes existing cells.

## 2. Configure
```bash
cp .env.example .env
```

| Setting | Meaning |
|---|---|
| `SPREADSHEET_ID_HPMP` | HPMP sheet: the part of its URL between `/d/` and `/edit` |
| `GOOGLE_APPLICATION_CREDENTIALS_HPMP` | Full path to its key file, with forward slashes (`C:/keys/hpmp.json`) |
| `SPREADSHEET_ID_ALAT` | Equipment sheet ID (optional until the calibration pages are used) |
| `GOOGLE_APPLICATION_CREDENTIALS_ALAT` | Its key file. Optional: if omitted, the HPMP key is used, so share the equipment sheet with that service account too |
| `CACHE_TTL_SECONDS` | How long sheet data is cached (default 300) |
| `REQUEST_TIMEOUT_SECONDS` | Google API timeout (default 20) |
| `COOKIE_SECURE` | `true` only when served over HTTPS (the Docker image sets it) |

### Where to keep the key
A key file can create and change data in your sheets, so treat it like a password.
- Best: a local folder outside the project, such as `C:/keys/`.
- A Google Drive folder works only if it is **private** (shared with nobody and not a shared drive) and the file is available offline. When Drive streams files on demand, the app fails with "file not found" while Drive is closed or offline.
- Never place it inside this project folder, in a zip, or in a chat.

## 3. Create the first account
Accounts are stored in a hidden `_USERS` tab (created automatically). Passwords are saved only as salted hashes.
```bash
cd backend
uv sync
uv run python -m scripts.create_user <username> --role admin
```
Roles: `viewer` (read), `editor` (read and enter data), `admin`. To disable someone, open the sheet (right-click a tab > **Hidden sheets** > `_USERS`) and set `active` to FALSE; it takes effect within about 30 seconds. Do not edit the password hash by hand.

## 4. Run
Terminal 1:
```bash
cd backend
uv sync
uv run python -m scripts.check_connection   # lists the worksheets it can read
uv run uvicorn app.main:app --reload
```
Terminal 2:
```bash
cd frontend
npm install
npm run dev
```
Open <http://localhost:5173> and log in with the account you created.

Use `localhost`, not `127.0.0.1`, so the login cookie is sent.

## 5. Verify
```bash
cd backend
uv run pytest
uv run python -m scripts.summary   # prints the headline figures for comparison with the sheet
```

## Adapting it to changes in the sheet
Everything sheet-specific is in `backend/app/mapping.toml`: tab names, column headers, document
columns and client aliases. Restart the backend after editing it.

## Troubleshooting
| Problem | Fix |
|---|---|
| `No module named 'app'` / `'scripts'` | Run the command inside `backend/` |
| `Invalid SSL_CERT_FILE` | `unset SSL_CERT_FILE` (often left by Conda) |
| `invalid peer certificate` from uv | `export UV_SYSTEM_CERTS=true`, then `uv sync` |
| Certificate error from npm | `export NODE_OPTIONS="--use-system-ca"` |
| `ERR_MODULE_NOT_FOUND` in `node_modules` | `rm -rf node_modules && npm install` |
| `Cannot read the spreadsheet` | Check the ID, the key path, and that the sheet is shared with the service account |
| `Field required` at startup | `.env` must use the `_HPMP` / `_ALAT` names shown in `.env.example` |
| `Cannot save to the spreadsheet` | The service account needs **Editor** access to the sheet |
| `404` on port 8000 | Normal in development; use port 5173. API docs pages are disabled |
