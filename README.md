<h1 align="center">HMPM Monitoring Dashboard</h1>

<p align="center">
  A web dashboard that turns an order-monitoring Google Sheet into trends,<br />
  document progress and an invoice tracker, so the team no longer has to read the spreadsheet.
</p>

<p align="center">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" />
  <img alt="Vue 3" src="https://img.shields.io/badge/Vue-3-4FC08D?logo=vuedotjs&logoColor=white" />
  <img alt="Tailwind CSS" src="https://img.shields.io/badge/Tailwind-CSS-06B6D4?logo=tailwindcss&logoColor=white" />
  <img alt="Docker" src="https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white" />
</p>

<p align="center">
  <img src="docs/images/dashboard.png" alt="Dashboard overview" width="900" />
</p>

> Screenshots use synthetic data. The real spreadsheet and its figures are not part of this repository.

## Why this exists

Job status lived in a large spreadsheet: which reports were issued, which documents were
signed, which invoices were still open. Answering a simple question meant scrolling through
hundreds of rows. This dashboard reads the same sheet and shows the answers directly, while
the sheet remains the single source of truth.

## Features

- **Overview:** job count, known job value, invoice items and fees, each with its data coverage stated.
- **Trends:** jobs and value per month, and top clients, with click-through to the underlying jobs.
- **Document progress:** done, not done and blank counts for every required document.
- **Invoice tracker:** status by group, with order and report numbers matched from the job register.
- **Equipment:** calibration and Tera Ditmet with automatic status (expired, due soon, OK), search, filters, and add / renew forms for editors.
- **Data explorer:** search, client and month filters, sorting and pagination over all jobs.
- **Data honesty:** missing values are never shown as zero; gaps and duplicate order numbers are surfaced.
- **Responsive:** usable on desktop, tablet and phone.
- **Access control:** personal accounts with roles (viewer, editor, admin), rate-limited login, and an audit log of every write.

<table>
  <tr>
    <td><img src="docs/images/job-panel.png" alt="Jobs behind a chart bar" /></td>
    <td><img src="docs/images/data-explorer.png" alt="Data explorer" /></td>
  </tr>
  <tr>
    <td align="center"><sub>Click a bar to see its jobs, orders and report numbers</sub></td>
    <td align="center"><sub>Searchable, sortable job explorer</sub></td>
  </tr>
</table>

## Architecture

```mermaid
flowchart LR
    Sheet[(Google Sheet)] -- "Sheets API v4" --> API
    subgraph Server [One Docker service]
        API[FastAPI backend<br/>clean, cache, aggregate]
        UI[Built Vue frontend]
        API --- UI
    end
    Team((Team)) -- "HTTPS + personal login" --> UI
```

- The browser never sees Google credentials; only the backend does.
- Sheet reads are cached (5 minutes by default), and **Refresh** forces a new read.
- Tab names, column names and client aliases live in one file, [`mapping.toml`](backend/app/mapping.toml), not in the code.
- Rows are located by header name rather than position, so inserted columns do not break parsing.

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python, FastAPI, Pydantic, Google Sheets API v4 |
| Frontend | Vue 3 (Composition API), Vite, Vue Router, Tailwind CSS, Apache ECharts |
| Tooling | uv, pytest, GitHub Actions, Docker |
| Hosting | Render (blueprint included) |

## Security

- The service account has Editor access, but the code only **adds** rows (into the first empty row, refusing any row that already has data) and creates its own tabs. It never edits or deletes existing cells. Typed values are stored as literal text; the only formulas written are fixed ones built by the application (due date, days left, status).
- Credentials only through environment variables and a mounted secret file; nothing is committed.
- HttpOnly, SameSite=Strict, Secure (over HTTPS) session cookie; passwords stored only as salted scrypt hashes and compared in constant time; role and account status re-checked on every request.
- Login lock-out after repeated failures; generic error messages that hide Google details.
- API documentation pages are disabled so nothing is reachable before login.

## Quality

- Automated tests cover parsing, calculations, filtering, caching, error hiding and authentication.
- CI runs backend tests and a production frontend build on every push and pull request.
- Parsing is built around real-world issues found in the source sheet: mixed currency formats,
  text dates, spelling variants of client names and missing values.

## Documentation

| | |
|---|---|
| [Getting started](docs/getting-started.md) | Run it locally, configure Google access, troubleshoot |
| [Deployment](docs/deployment.md) | GitHub, Render, operating notes |
| [Data model](docs/data-model.md) | Sources, cleaning rules, definitions of every figure |

## Project layout

```
backend/    FastAPI app, data processing, tests
frontend/   Vue app (dashboard, explorer, login)
docs/       Guides and screenshots
render.yaml Render blueprint
Dockerfile  Single-service production image
```

## Status and limitations

Working prototype, verified against the live spreadsheet during development.

**In progress:** data entry for jobs, calibration and invoices. The account, role, audit and safe-write foundation is in place; the entry forms are not built yet.

- Accounts are created by an administrator with a script; there is no self-service password change yet.
- Sessions are held in memory and end on restart.
- Data refreshes on demand or after the cache expires; an open page does not update itself.
- The IWO worksheets are not included yet.
- Value totals are lower bounds while the source sheet has jobs without a value.
