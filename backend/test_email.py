
from mailer import send_contact_email, CONTACT_RECIPIENT

send_contact_email(
    name="SMTP Test",
    sender_email="macharyakc@gmail.com",
    message="This is a test email from my Python application."
)

print("Email accepted by the SMTP server.")
