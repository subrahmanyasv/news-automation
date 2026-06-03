# ─────────────────────────────────────────────
#  AGENT 5 — Delivery Agent
#
#  Job    : Send the HTML email via Gmail App Password (SMTP)
#  Input  : HTML email string from Composer Agent
#  Output : Email delivered to inbox
#  LLM    : No
# ─────────────────────────────────────────────

import os
import logging
import sys
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import (
    EMAIL_SUBJECT,
)

# Load credentials from .env (moved from settings.py)
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

SENDER_EMAIL = os.getenv("SENDER_EMAIL")
RECIPIENT_EMAIL = os.getenv("RECIPIENT_EMAIL")
GOOGLE_APP_PASSWORD = os.getenv("GOOGLE_APP_PASSWORD")

logger = logging.getLogger(__name__)


def delivery_agent(email_html: str) -> bool:
    """
    Sends the HTML email via Gmail SMTP using an App Password.

    Args:
        email_html: HTML string from composer_agent()

    Returns:
        True if sent successfully, False otherwise
    """
    try:
        message = _build_email(email_html)
        _send_email(message)
        logger.info(f"Delivery Agent: Email sent to {RECIPIENT_EMAIL}")
        return True

    except Exception as e:
        logger.error(f"Delivery Agent failed: {e}")
        return False


# ── Email Construction ────────────────────────

def _build_email(html_content: str):
    """Build the MIME email object."""
    today = datetime.now().strftime("%B %d, %Y")

    message = MIMEMultipart("alternative")
    message["Subject"] = f"{EMAIL_SUBJECT} — {today}"
    message["From"]    = SENDER_EMAIL
    message["To"]      = RECIPIENT_EMAIL

    # Plain text fallback (for email clients that don't render HTML)
    plain_text = "Your morning news digest is ready. Please view this email in an HTML-capable client."
    message.attach(MIMEText(plain_text, "plain"))

    # HTML version
    message.attach(MIMEText(html_content, "html"))

    return message


def _send_email(message):
    """Send the email via Gmail SMTP using secure TLS connection."""
    smtp_server = "smtp.gmail.com"
    port = 587  # For starttls

    # Create a secure SSL context
    context = ssl.create_default_context()

    # Establish connection and send email
    with smtplib.SMTP(smtp_server, port) as server:
        server.starttls(context=context)  # Upgrade connection to secure TLS
        server.login(SENDER_EMAIL, GOOGLE_APP_PASSWORD)
        server.sendmail(SENDER_EMAIL, RECIPIENT_EMAIL, message.as_string())


# ── Local test (dry run — prints email instead of sending) ───

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Dry run: just print what would be sent
    sample_html = "<html><body><h1>Test Digest</h1><p>This is a test email.</p></body></html>"

    print("=== DRY RUN — Email would be sent with: ===")
    print(f"From:    {SENDER_EMAIL}")
    print(f"To:      {RECIPIENT_EMAIL}")
    print(f"Subject: {EMAIL_SUBJECT}")
    print(f"HTML length: {len(sample_html)} characters")
    print("\nTo actually send, call delivery_agent(html) from pipeline.py")