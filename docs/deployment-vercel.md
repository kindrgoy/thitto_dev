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

## Sessions
Login uses a signed, stateless cookie, so it works across Vercel instances. Set the environment variable `SESSION_SECRET` (32+ random characters; generate with `python -c "import secrets; print(secrets.token_urlsafe(48))"`) in the Vercel project. Without it, logins only work inside one instance and the app logs a warning. Changing the secret logs everyone out.

Remaining limits: the failed-login counter is still per instance, so the 5-attempts lock is weaker on Vercel (rely on strong passwords); logout clears the cookie but cannot revoke a copied one before its 8 hours end (disabling the account in `_USERS` revokes it at once).

## Local verification

From the repository root, install the Vercel CLI and run `vercel dev` to exercise the frontend proxy, binding, and backend together. Confirm `/`, `/api/health`, `/api/login`, and authenticated endpoints. The backend has no public rewrite in this configuration.
