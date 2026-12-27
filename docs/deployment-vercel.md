# Vercel Services deployment

This repository uses one Vercel project with two services:

- `frontend` (Vite/Vue 3) is the only public service.
- `backend` (FastAPI) is internal and is reached only through the frontend's server-side API proxy.

The frontend's `api/[...path].js` function forwards `/api/*` requests to the backend using the Vercel-injected `BACKEND_INTERNAL_URL` binding. Do not create this variable manually. The browser continues to call same-origin `/api/...` URLs.

## Backend environment variables

Set these in the Vercel project environment settings for the backend service (Production, Preview, and Development as appropriate):

- `SPREADSHEET_ID_HPMP` (required)
- `GOOGLE_APPLICATION_CREDENTIALS_HPMP_JSON` (required): the complete service-account JSON object as the environment variable value. Do not commit the JSON key file.
- `SPREADSHEET_ID_ALAT` (optional, when the equipment spreadsheet is enabled)
- `GOOGLE_APPLICATION_CREDENTIALS_ALAT_JSON` (optional; omit to reuse the HPMP service-account JSON)
- `COOKIE_SECURE=true` (required for HTTPS deployment)
- `CACHE_TTL_SECONDS` (optional; defaults to 300)
- `REQUEST_TIMEOUT_SECONDS` (optional; defaults to 20)

For local development, the existing `GOOGLE_APPLICATION_CREDENTIALS_HPMP` and `GOOGLE_APPLICATION_CREDENTIALS_ALAT` file-path settings remain supported.

## Important production limitation: sessions

The current application stores login sessions and failed-login counters in module-level Python dictionaries (`backend/app/auth.py`). Vercel Functions may run requests in different or newly started instances, so in-memory session state is not durable or shared. A user may be logged out unexpectedly, and login rate-limit state may differ between instances. Before relying on this deployment for production or sensitive data, replace this with a durable shared session/rate-limit store or a properly signed stateless session design, and test login across multiple instances.

## Local verification

From the repository root, install the Vercel CLI and run `vercel dev` to exercise the frontend proxy, binding, and backend together. Confirm `/`, `/api/health`, `/api/login`, and authenticated endpoints. The backend has no public rewrite in this configuration.
