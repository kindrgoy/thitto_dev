# Deployment

The app ships as **one Docker service**: the build stage compiles the frontend, and FastAPI
serves both the API and the built pages. GitHub stores the code; [Render](https://render.com)
runs it. GitHub Pages cannot host this app because it needs a Python server.

> The dashboard shows client names and prices. Get the data owner's approval before hosting it
> with a third party, and keep the repository **private**.

## 1. Push to GitHub
```bash
git init
git add .
git status        # .env and key files must not appear
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<user>/<repository>.git
git push -u origin main
```
Pushes and pull requests run the CI workflow (backend tests and a frontend build).

## 2. Deploy on Render
1. **New > Blueprint**, then select the repository. Render reads [`render.yaml`](../render.yaml).
2. Enter `SPREADSHEET_ID_HPMP` and `SPREADSHEET_ID_ALAT` when asked.
3. Open the created service: **Environment > Secret Files > Add**, add `hpmp-service-account.json` and paste its key contents. Add `alat-service-account.json` for the equipment sheet if it uses a separate key.
4. Deploy. The health check is `/api/health`. Later pushes to `main` redeploy automatically.
5. Create accounts from a computer that has the same `.env` and key (see [Getting started](getting-started.md#3-create-the-first-account)); they go to the same sheet, so the online service sees them within about 30 seconds.

Prefer manual setup? Create a **Web Service**, choose **Docker** and the **Free** instance, and add the same variables and secret file.

## Free plan behaviour
Per the [Render documentation](https://render.com/docs/free) (checked December 2026):
- the service sleeps after 15 idle minutes and takes about a minute to wake;
- it can restart at any time, which logs users out (sessions are in memory);
- there are 750 free instance hours per month.

Open the site a minute before a demo.

## Operating notes
- **Accounts:** create them with `scripts.create_user`. Disable one by setting `active` to FALSE in the hidden `_USERS` tab.
- **Access level:** the service account needs **Editor** access to the sheet. Treat its key as sensitive, because anyone holding it can change the sheet.
- **Rotate the Google key:** create a new key, update the secret file, then delete the old key in Google Cloud.
- **Login lock-out** (5 wrong attempts, 5 minutes) counts by client address. Behind a proxy that may be shared, so use long passwords.
