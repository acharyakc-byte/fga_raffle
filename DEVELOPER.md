# FGA Raffle: developer handover

## What it is
A website that sells tickets for several raffles, shown as cards. Each raffle has its own ticket price, ticket cap, prizes, ticket colour and draw. An admin page (`/#admin`) manages the raffles and runs the draws.

## Tech stack and versions
| Part | Technology | Version |
|---|---|---|
| Frontend | React, React DOM | 18.3.1 |
| Build tool | Vite, @vitejs/plugin-react | 5.4.8, 4.3.1 |
| Backend | FastAPI | 0.115.0 |
| Server | Uvicorn (`[standard]`) | 0.30.6 |
| Database layer | SQLAlchemy | 2.0.35 |
| Auth | PyJWT (HS256) | 2.9.0 |
| PDF tickets | reportlab | 4.2.5 |
| Database | SQLite (dev), PostgreSQL planned for hosting | n/a |
| Runtime | Python 3.12 or 3.13, Node 18 or newer | n/a |

- **Python 3.15 breaks the install.** `pyyaml` and other packages have no ready-built Windows files for it. Use 3.12 or 3.13.
- **Unsupported Python:** if you must run on one, install `uvicorn` without `[standard]`.
- **Language:** the frontend is plain JavaScript (JSX), not TypeScript.

## Project layout
```
backend/main.py            whole API: models, public + admin routes, draw logic, email
backend/pdf_tickets.py     builds the ticket PDF that is emailed (reportlab)
backend/.env.example       settings template
frontend/src/App.jsx       Public site (RaffleCard) + Admin page + hash routing
frontend/src/Tickets.jsx   Ticket, TicketStack, TicketsModal
frontend/src/ticket.css    realistic ticket design
frontend/src/styles.css    brown theme, cards, admin, popup
frontend/src/api.js        fetch wrapper for every API call
frontend/vite.config.js    proxies /api to http://localhost:8000
```

## Data model
- **Raffle**: title, subtitle, price_cents, cap, tone (pink, yellow, blue or green), active (visible on site).
- **Prize**: raffle_id, rank, name, value.
- **Draw**: raffle_id, status (open or drawn). Each raffle always has one open round, and a new one opens after each draw.
- **Ticket**: draw_id, number, name, email.
- **Winner**: draw_id, rank, prize, ticket number, name.

## API
- **Public:** `GET /api/raffles`, `POST /api/raffles/{id}/checkout`, `POST /api/raffles/{id}/my-tickets/code` (email a one-time code) and `POST /api/raffles/{id}/my-tickets` (code + email, returns the tickets), `POST /api/tickets/resend`.
- **Admin (Bearer token):** `POST /api/admin/login`, `GET` and `POST /api/admin/raffles`, `PUT` and `DELETE /api/admin/raffles/{id}`, `GET /api/admin/raffles/{id}/tickets`, `POST /api/admin/raffles/{id}/draw`.
- **Interactive docs:** `http://localhost:8000/docs`.

## Key behaviours
- **Draw:** done on the server with Python's `secrets` module, one distinct ticket per prize. The browser only plays back the result as an animation.
- **New raffles** start hidden until "Visible on website" is ticked.
- **Deleting a raffle** is blocked once it has sales or draw history. Hide it instead.
- **Lowering the cap** can't go below tickets already sold.
- **Email PDF:** checkout books the tickets, then emails them as a PDF (3 tickets per A4 page, same look as the website ticket). The response includes `emailed: true/false`. If the mail fails the tickets stay booked, and the site shows them in a stack so the buyer can open them and use "Email my tickets again".
- **After a successful email** the site shows a confirmation and clears the tickets under the buy button. Buyers get them back any time with **View My Tickets**: they enter their email, receive a 6-digit code by email, enter it, and the tickets for the raffle's current round appear in the popup, with a resend button (60-second limit per raffle and email).
- **Code rules:** the code is emailed only if that email has tickets in the raffle, but the API answers the same either way, so it can't be used to discover buyers. Codes expire after 10 minutes, work once, die after 5 wrong tries, and only a hash is stored (table `login_codes`).
- **Dev mode:** with `SMTP_HOST` empty nothing is sent. The email text is printed in the backend terminal and the PDF is saved to `backend/outbox/` so you can open it.
- **Limits:** code requests (10 per 10 minutes per IP, 5 per hour per raffle and email), code checks (30 per 10 minutes per IP) and resends (10 per hour per email). Stored in memory. Behind a proxy the IP is the proxy's, so configure forwarded headers first.
- In dev mode the code is printed in the backend terminal.

## Configuration (environment variables)
| Variable | Default / note |
|---|---|
| `DATABASE_URL` | `sqlite:///raffle_v2.db` |
| `ADMIN_PASSWORD` | `0000` (change it) |
| `JWT_SECRET` | dev value (change it) |
| `CORS_ORIGINS` | `http://localhost:5173` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `MAIL_FROM` | optional; with `SMTP_HOST` empty, emails print in the backend terminal |

The backend does not read `.env` files itself, so set variables in the shell or on the host.

## Conventions
- **Brown theme:** all colours are variables at the top of `styles.css` (`--brown`, `--brown-d`, `--gold` and others), with a dark mode.
- **Ticket styling:** classes inside the ticket are prefixed `t-` to avoid clashes. Sizes use container units (`cqw`), so the ticket scales with its wrapper width.
- **Animations:** keep to the existing ones. The countdown component is still in `App.jsx` but commented out of the page.
- **Money** is always stored in cents.

## Known gaps and to-do
1. **Checkout is a stub:** it issues tickets with no payment. Add Stripe and issue tickets only after the payment webhook confirms.
2. **No scheduler:** draws run only when an admin clicks the button. Add a scheduled job and winner emails if needed.
3. **Single shared admin password:** move to hashed admin accounts, and add rate limiting on login.
4. **Ticket numbering** is safe for low traffic. For high traffic, lock the database row or add a unique constraint on draw and number.
5. **Resend isn't code-protected:** `POST /api/tickets/resend` only emails the PDF to the address that bought, so it leaks nothing, but it can be used to send a buyer repeated emails (limited to one a minute).
6. **Rate limits** (resend and lookup) are stored in memory, so it resets on restart and isn't shared across servers.
7. **No migrations:** tables are created automatically but never altered. Add Alembic before the schema changes again.
8. **Hosting** needs PostgreSQL (SQLite files are lost on redeploy) and a `VITE_API_URL` setting in `api.js`.
9. **No automated tests yet.**
10. **Legal:** check the raffle and gaming rules for your state before launch.

## Running locally (Windows PowerShell)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:ADMIN_PASSWORD = "your-password"
$env:JWT_SECRET = "a-long-random-string"
python -m uvicorn main:app --reload
```
In a second window:
```powershell
cd frontend
npm install
npm run dev
```
The site is at `http://localhost:5173` and the admin page at `http://localhost:5173/#admin`.
