"""Sends the raffle emails through whichever mail service you use. Only the Python standard library is needed.

Pick the service with MAIL_PROVIDER (settings are plain environment variables):

  (empty)   dev mode: print the email in the terminal and save the PDF to backend/outbox/
  gmail, m365, yahoo, icloud, zoho, sendgrid, mailgun, brevo, postmark
            ready-made SMTP settings; you only add SMTP_USER, SMTP_PASS and MAIL_FROM
  smtp      any other SMTP server: also set SMTP_HOST (and SMTP_PORT / SMTP_SECURITY if not 587 + starttls)
  graph     Microsoft 365 through the Graph API (no SMTP, no mailbox password; see .env.example)
  brevo_api Brevo (free plan) over HTTPS; works on hosts that block SMTP ports. Needs BREVO_API_KEY and a verified MAIL_FROM

SMTP_HOST, SMTP_PORT, SMTP_SECURITY (starttls | ssl | none), SMTP_USER, SMTP_PASS always override a preset.
If MAIL_PROVIDER is empty but SMTP_HOST is set, "smtp" is assumed, so older setups keep working.
"""
import base64
import json
import os
import smtplib
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage

# provider: (host, port, security)
PRESETS = {
    "gmail":    ("smtp.gmail.com", 587, "starttls"),
    "m365":     ("smtp.office365.com", 587, "starttls"),
    "yahoo":    ("smtp.mail.yahoo.com", 465, "ssl"),
    "icloud":   ("smtp.mail.me.com", 587, "starttls"),
    "zoho":     ("smtp.zoho.com", 465, "ssl"),          # Zoho outside the US: set SMTP_HOST (smtp.zoho.com.au, smtp.zoho.eu ...)
    "sendgrid": ("smtp.sendgrid.net", 587, "starttls"),  # SMTP_USER is the word: apikey
    "mailgun":  ("smtp.mailgun.org", 587, "starttls"),   # EU region: set SMTP_HOST=smtp.eu.mailgun.org
    "brevo":    ("smtp-relay.brevo.com", 587, "starttls"),
    "postmark": ("smtp.postmarkapp.com", 587, "starttls"),
}
PROVIDERS = sorted(PRESETS) + ["smtp", "graph", "brevo_api"]


def _env(name, default=""):
    return (os.getenv(name) or default).strip()


def settings():
    """Work out what to do from the environment. Raises ValueError with a plain-English message if it's incomplete."""
    host = _env("SMTP_HOST")
    provider = _env("MAIL_PROVIDER").lower() or ("smtp" if host else "console")
    if provider == "console":
        return {"provider": "console"}

    if provider == "graph":
        cfg = {"provider": "graph", "tenant": _env("GRAPH_TENANT_ID"), "client_id": _env("GRAPH_CLIENT_ID"),
               "secret": _env("GRAPH_CLIENT_SECRET"), "sender": _env("MAIL_FROM"),
               "login_url": _env("GRAPH_LOGIN_URL", "https://login.microsoftonline.com").rstrip("/"),
               "api_url": _env("GRAPH_API_URL", "https://graph.microsoft.com/v1.0").rstrip("/")}
        missing = [n for n, k in (("GRAPH_TENANT_ID", "tenant"), ("GRAPH_CLIENT_ID", "client_id"),
                                  ("GRAPH_CLIENT_SECRET", "secret"), ("MAIL_FROM", "sender")) if not cfg[k]]
        if missing:
            raise ValueError("MAIL_PROVIDER=graph needs " + ", ".join(missing))
        return cfg

    if provider == "brevo_api":
        cfg = {"provider": "brevo_api", "key": _env("BREVO_API_KEY"), "sender": _env("MAIL_FROM"),
               "name": _env("MAIL_FROM_NAME", "FGA Raffle"), "api_url": _env("BREVO_API_URL", "https://api.brevo.com/v3").rstrip("/")}
        missing = [n for n, k in (("BREVO_API_KEY", "key"), ("MAIL_FROM", "sender")) if not cfg[k]]
        if missing:
            raise ValueError("MAIL_PROVIDER=brevo_api needs " + ", ".join(missing))
        return cfg

    if provider not in PROVIDERS:
        raise ValueError(f"Unknown MAIL_PROVIDER '{provider}'. Use one of: {', '.join(PROVIDERS)} (or leave empty for dev mode)")
    h, p, sec = PRESETS.get(provider, ("", 587, ""))
    host = host or h
    port = int(_env("SMTP_PORT", str(p)))
    security = (_env("SMTP_SECURITY") or sec or ("ssl" if port == 465 else "starttls")).lower()
    if security not in ("starttls", "ssl", "none"):
        raise ValueError("SMTP_SECURITY must be starttls, ssl or none")
    user = _env("SMTP_USER")
    password = _env("SMTP_PASS")
    if provider == "gmail":
        password = password.replace(" ", "")        # Google shows app passwords in groups of four
    sender = _env("MAIL_FROM") or (user if "@" in user else "")
    if not host:
        raise ValueError("MAIL_PROVIDER=smtp needs SMTP_HOST")
    if not sender:
        raise ValueError("Set MAIL_FROM to the address the emails should come from")
    return {"provider": provider, "host": host, "port": port, "security": security,
            "user": user, "password": password, "sender": sender}


def describe():
    """One line for the startup log. Never includes passwords."""
    try:
        c = settings()
    except ValueError as e:
        return f"NOT CONFIGURED: {e}"
    if c["provider"] == "console":
        return "dev mode (emails are printed in this terminal; PDFs go to backend/outbox/)"
    if c["provider"] == "graph":
        return f"Microsoft Graph as {c['sender']}"
    if c["provider"] == "brevo_api":
        return f"Brevo API as {c['sender']}"
    return f"{c['provider']} via {c['host']}:{c['port']} ({c['security']}) from {c['sender']}"


# ---------------------------------------------------------------- SMTP
def _smtp_hint(cfg, e):
    p = cfg["provider"]
    if isinstance(e, smtplib.SMTPAuthenticationError):
        if p == "gmail":
            return "Gmail rejected the login. Turn on 2-Step Verification, create an App Password at myaccount.google.com/apppasswords and use that as SMTP_PASS."
        if p == "m365":
            return ("Microsoft 365 rejected the login. Check the password, that SMTP AUTH is enabled for the mailbox, "
                    "and that Security Defaults/MFA aren't blocking basic auth. Microsoft is phasing basic-auth SMTP out, so MAIL_PROVIDER=graph is the safer choice.")
        if p in ("yahoo", "icloud"):
            return "This service needs an app-specific password, not your normal password."
        if p == "sendgrid":
            return "For SendGrid, SMTP_USER must be the word apikey and SMTP_PASS the API key."
        return "The server rejected the username or password."
    if isinstance(e, smtplib.SMTPServerDisconnected):
        return (f"The server closed the connection. Port {cfg['port']} with '{cfg['security']}' may be wrong: "
                "587 normally uses starttls and 465 uses ssl.")
    if isinstance(e, smtplib.SMTPSenderRefused):
        return "The server refused the sender. MAIL_FROM must be the mailbox you log in with (or an address it is allowed to send as)."
    if isinstance(e, socket.gaierror):
        return f"The host name {cfg['host']} could not be found. Check SMTP_HOST and your DNS."
    if isinstance(e, (TimeoutError, ConnectionRefusedError, ssl.SSLError, OSError)):
        return f"Could not connect to {cfg['host']}:{cfg['port']}. A firewall, antivirus or your internet provider may block that port; try another provider or port."
    return ""


def _send_smtp(cfg, msg):
    ctx = ssl.create_default_context()
    try:
        client = (smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=20, context=ctx) if cfg["security"] == "ssl"
                  else smtplib.SMTP(cfg["host"], cfg["port"], timeout=20))
        with client as s:
            s.ehlo()
            if cfg["security"] == "starttls":
                s.starttls(context=ctx)
                s.ehlo()
            if cfg["user"]:
                s.login(cfg["user"], cfg["password"])
            s.send_message(msg)
    except Exception as e:
        raise RuntimeError(f"{type(e).__name__}: {e}. {_smtp_hint(cfg, e)}".strip()) from e


# ---------------------------------------------------------------- Microsoft Graph
_token = {"value": "", "exp": 0.0}


def _post(url, data, headers):
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except urllib.error.URLError as e:
        raise RuntimeError(f"Could not reach Microsoft ({e.reason}). Check the internet connection and firewall.") from e


def _json(raw):
    try:
        return json.loads(raw or b"{}")
    except ValueError:
        return {}


def _graph_token(cfg):
    if _token["value"] and time.time() < _token["exp"] - 60:
        return _token["value"]
    body = urllib.parse.urlencode({"client_id": cfg["client_id"], "client_secret": cfg["secret"],
                                   "scope": "https://graph.microsoft.com/.default", "grant_type": "client_credentials"}).encode()
    status, raw = _post(f"{cfg['login_url']}/{cfg['tenant']}/oauth2/v2.0/token", body,
                        {"Content-Type": "application/x-www-form-urlencoded"})
    data = _json(raw)
    if status != 200 or "access_token" not in data:
        why = (data.get("error_description") or f"HTTP {status}").splitlines()[0]
        raise RuntimeError(f"Microsoft sign-in failed: {why}. Check the tenant ID, client ID and client secret (secrets expire).")
    _token.update(value=data["access_token"], exp=time.time() + int(data.get("expires_in", 3600)))
    return _token["value"]


def _send_graph(cfg, to, subject, body, pdf, filename):
    message = {"subject": subject, "body": {"contentType": "Text", "content": body},
               "toRecipients": [{"emailAddress": {"address": to}}]}
    if pdf:
        message["attachments"] = [{"@odata.type": "#microsoft.graph.fileAttachment", "name": filename,
                                   "contentType": "application/pdf", "contentBytes": base64.b64encode(pdf).decode()}]
    payload = json.dumps({"message": message, "saveToSentItems": False}).encode()
    url = f"{cfg['api_url']}/users/{urllib.parse.quote(cfg['sender'])}/sendMail"
    status, raw = _post(url, payload, {"Authorization": "Bearer " + _graph_token(cfg), "Content-Type": "application/json"})
    if status == 401:
        _token["value"] = ""                      # force a fresh token next time
    if status != 202:
        why = _json(raw).get("error", {}).get("message") or raw[:200].decode(errors="replace")
        hint = ""
        if status in (401, 403):
            hint = (f" Check that the app is allowed to send as {cfg['sender']}: in Exchange Online assign it the "
                    f"'Application Mail.Send' role scoped to that mailbox (see GRAPH_SETUP.md). "
                    f"New permissions can take 30 minutes to 2 hours to apply.")
        elif status == 404:
            hint = f" {cfg['sender']} must be a real mailbox in your tenant."
        raise RuntimeError(f"Microsoft Graph refused the email (HTTP {status}): {why}.{hint}")


# ---------------------------------------------------------------- Brevo (HTTPS API)
def _send_brevo(cfg, to, subject, body, pdf, filename):
    payload = {"sender": {"name": cfg["name"], "email": cfg["sender"]}, "to": [{"email": to}],
               "subject": subject, "textContent": body}
    if pdf:
        payload["attachment"] = [{"name": filename, "content": base64.b64encode(pdf).decode()}]
    status, raw = _post(f"{cfg['api_url']}/smtp/email", json.dumps(payload).encode(),
                        {"api-key": cfg["key"], "accept": "application/json", "content-type": "application/json"})
    if status not in (200, 201, 202):
        why = _json(raw).get("message") or raw[:200].decode(errors="replace")
        hint = ""
        if status in (401, 403):
            hint = " Check BREVO_API_KEY (an API key, not an SMTP key) and that the account is active."
        elif status == 400:
            hint = f" MAIL_FROM ({cfg['sender']}) must be a verified sender in Brevo."
        raise RuntimeError(f"Brevo refused the email (HTTP {status}): {why}.{hint}")


# ---------------------------------------------------------------- public entry point
def send_email(to, subject, body, pdf=None, filename="tickets.pdf"):
    """Send one plain-text email, optionally with a PDF attached. Raises RuntimeError with a helpful message on failure."""
    try:
        cfg = settings()
    except ValueError as e:
        raise RuntimeError(f"Email isn't set up: {e}") from e

    if cfg["provider"] == "console":                # dev mode
        print(f"[email stub] to={to}\nsubject={subject}\n{body}\n")
        if pdf:
            os.makedirs("outbox", exist_ok=True)
            path = os.path.join("outbox", f"{int(time.time())}-{filename}")
            with open(path, "wb") as f:
                f.write(pdf)
            print(f"[email stub] PDF saved to {path}")
        return

    if cfg["provider"] == "graph":
        return _send_graph(cfg, to, subject, body, pdf, filename)
    if cfg["provider"] == "brevo_api":
        return _send_brevo(cfg, to, subject, body, pdf, filename)

    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = cfg["sender"], to, subject
    msg.set_content(body)
    if pdf:
        msg.add_attachment(pdf, maintype="application", subtype="pdf", filename=filename)
    _send_smtp(cfg, msg)
