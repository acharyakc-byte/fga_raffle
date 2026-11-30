# Deploying the FGA Raffle app on free hosting

Free stack used here
- **Backend (FastAPI):** Render free web service. It sleeps after 15 minutes without traffic and takes about a minute to wake.
- **Database:** Neon free PostgreSQL (does not expire; Render's own free Postgres does).
- **Frontend (React):** Render free static site. Netlify or Cloudflare Pages work too (see the end).
- **Email:** Microsoft Graph or Brevo over HTTPS. **Render's free plan blocks SMTP ports 25, 465 and 587**, so Gmail/SMTP setups will time out there.

Free tiers are for demos and staging reviews, not for a real launch (no uptime promise, cold starts).

## 1. Put the project on GitHub
Create a (private) repository and push the project folder so that `backend/`, `frontend/` and `render.yaml` are at the top level. `.env` files and `node_modules` are already ignored.

## 2. Create the database (Neon)
1. Sign up at neon.tech (no card), create a project, pick a region near your users (Sydney if available).
2. Copy the **direct** connection string (no `-pooler` in the host name). It looks like `postgresql://user:password@ep-xxxx.region.aws.neon.tech/dbname?sslmode=require`.
3. The app converts it for you; just paste it as `DATABASE_URL`. Tables are created on first start.

## 3. Choose how email is sent (and test it on your laptop first)
- **Microsoft 365:** `MAIL_PROVIDER=graph`, `GRAPH_TENANT_ID`, `GRAPH_CLIENT_ID`, `GRAPH_CLIENT_SECRET`, `MAIL_FROM` (the mailbox to send as). Setup (app registration, client secret, and limiting the app to one mailbox) is in `GRAPH_SETUP.md`.
- **Anything else:** Brevo free plan, `MAIL_PROVIDER=brevo_api`, `BREVO_API_KEY`, and `MAIL_FROM` = a sender address you verified in Brevo.
- Test locally: set the same variables in PowerShell, then `python test_mail.py you@example.com`.

## 4. Deploy on Render
1. Render dashboard > **New > Blueprint** > pick the repository. Render reads `render.yaml` and creates both services.
2. Fill in the prompted values: `DATABASE_URL`, `ADMIN_PASSWORD` (a strong one, not 0000), the mail settings from step 3. Leave `CORS_ORIGINS` and `VITE_API_URL` empty for now.
3. When both services are created, note their addresses (for example `https://fga-raffle-api.onrender.com` and `https://fga-raffle-site.onrender.com`).
4. Set `VITE_API_URL` on the **site** to the API address, and `CORS_ORIGINS` on the **API** to the site address (no trailing slash). Redeploy both (the site must be rebuilt, because the value is baked in at build time).

If the Blueprint option gives trouble, create the two services by hand with the same values as in `render.yaml`:
- Web Service: root `backend`, build `pip install -r requirements.txt`, start `uvicorn main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips "*"`, env var `PYTHON_VERSION=3.12.7`.
- Static Site: root `frontend`, build `npm install && npm run build`, publish directory `dist`.

## 5. Check it works
1. `https://<api>/api/health` shows `{"ok": true}`; `https://<api>/docs` shows the API.
2. Open the site (the first load may show "Waking up the server..."), the two sample raffles appear.
3. Go to `<site>/#admin`, sign in, edit a raffle, buy a ticket, check the email arrives with the PDF, run a draw.

## 6. Optional: stop the server sleeping
A free uptime monitor (UptimeRobot, cron-job.org) that opens `https://<api>/api/health` every 10 minutes keeps the free instance awake. One always-awake service fits inside Render's 750 free hours per month.

## 7. Keeping staging private
Free static sites are public to anyone with the link. For a team review, put Cloudflare Access (free for small teams) in front of the site, or just share the link only with the team and add `<meta name="robots" content="noindex">` to `frontend/index.html`.

## Using another host for the frontend
Any static host works, because the site talks to the API through `VITE_API_URL` and CORS: build with `npm run build`, publish `frontend/dist`, set `VITE_API_URL` at build time, and put the site address in the API's `CORS_ORIGINS`. Netlify and Cloudflare Pages free plans allow commercial use; Vercel's free Hobby plan is for non-commercial use only.

## Troubleshooting
- **Browser shows a CORS error:** `CORS_ORIGINS` on the API must exactly match the site address (https, no trailing slash). Redeploy the API after changing it.
- **Site says "Waking up the server":** normal on the free plan after idle time; it clears within about a minute.
- **Emails fail with a timeout:** you are using SMTP on Render free. Switch to `graph` or `brevo_api`.
- **`password authentication failed` / SSL errors:** re-copy the Neon string, use the direct (non-pooler) host and keep `sslmode=require`.
- **Draw/tickets vanished after redeploy:** the app is still using SQLite. Check that `DATABASE_URL` is set on the API service.
- Before real money or real customers: add payments (Stripe), move to a paid always-on plan, and check your local raffle laws.
