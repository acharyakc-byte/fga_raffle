
import os
import smtplib
import ssl
from email.message import EmailMessage
# from dotenv import load_dotenv

# load_dotenv()

GMAIL_ADDRESS = "maringantikc@gmail.com"
GMAIL_APP_PASSWORD = "spxlsveybhbqlbqz"
CONTACT_RECIPIENT = "macharyakc@gmail.com"


def send_contact_email(name, sender_email, message):
    email = EmailMessage()
    email["Subject"] = f"Website contact form: {name}"
    email["From"] = GMAIL_ADDRESS
    email["To"] = CONTACT_RECIPIENT
    email["Reply-To"] = sender_email

    email.set_content(
        f"New website contact form submission\n\n"
        f"Name: {name}\n"
        f"Email: {sender_email}\n\n"
        f"Message:\n{message}"
    )

    tls_context = ssl.create_default_context()

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=tls_context, timeout=20) as server:
        server.set_debuglevel(1)
        server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        server.send_message(email)
