"""Check your email settings before going live.

  1. Set the same MAIL_PROVIDER / SMTP_* / GRAPH_* / MAIL_FROM variables you use for the backend.
  2. Run:  python test_mail.py you@example.com
It sends a short email with a sample ticket PDF attached and tells you what went wrong if it fails.
"""
import sys
from mailer import send_email, describe

if len(sys.argv) < 2:
    sys.exit("Usage: python test_mail.py you@example.com")

print("Using:", describe())
pdf = None
try:
    from pdf_tickets import make_tickets_pdf
    pdf = make_tickets_pdf({"title": "Test Raffle", "tone": "pink", "price_cents": 500,
                            "prizes": [{"name": "1st Prize", "value": "Test prize"}]},
                           [{"number": 1, "name": "Test Buyer"}])
except Exception as e:                              # reportlab missing? still test plain sending
    print("(sample PDF skipped:", e, ")")

try:
    send_email(sys.argv[1], "FGA Raffle test email", "If you can read this, email sending works.", pdf, "FGA-Raffle-test.pdf")
    print("Sent. Check the inbox (and the spam folder).")
except Exception as e:
    sys.exit(f"FAILED: {e}")
