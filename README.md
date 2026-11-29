# FGA Raffle

FastAPI backend + React (Vite) frontend. The public site shows one card per raffle; each raffle has its own ticket price, ticket cap, prizes, ticket colour and draw. The admin page (`/#admin`) adds raffles and prizes, runs draws and shows sales.

## Run it (PowerShell)
Backend:
    cd backend
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    $env:ADMIN_PASSWORD = "your-password"
    $env:JWT_SECRET = "a-long-random-string"
    python -m uvicorn main:app --reload

Frontend (second window):
    cd frontend
    npm install
    npm run dev

## Flow
1. Admin logs in at `/#admin`, clicks **+ Add raffle**, sets title, price, cap, colour and prizes, ticks **Visible on website**, **Save**.
2. Visitors buy tickets on a raffle card and receive them by email as a PDF. **View My Tickets** asks for their email, shows their tickets in a popup and can email the PDF again.
3. Admin clicks **Run draw** on a card: winners are picked on the server, saved, the round closes and a fresh round opens.

## Notes
- The database file is now `raffle_v2.db` (tables changed). The old `raffle.db` is not used and can be deleted.
- Email: set `SMTP_*` in the environment to send real email. With `SMTP_HOST` empty, emails are printed in the backend terminal and the PDF is saved to `backend/outbox/`.
- Checkout is still a stub (no payment). Add Stripe before going live; issue tickets only after payment is confirmed.
- Change the default admin password and JWT secret before deploying.
