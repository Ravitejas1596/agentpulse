"""
Email delivery via Gmail SMTP.
Free, no API key required — just a Gmail address and App Password.
"""

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


def send_newsletter_email(to_email: str, subject: str, html_content: str, text_content: str = "") -> bool:
    """
    Send a newsletter email via Gmail SMTP.

    Args:
        to_email: Recipient email address
        subject: Email subject line
        html_content: HTML version of the newsletter
        text_content: Plain text fallback (optional)

    Returns:
        True if sent successfully, False otherwise

    Setup:
        1. Go to https://myaccount.google.com/apppasswords
        2. Generate an App Password for "Mail"
        3. Set GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env
    """
    gmail_address = os.getenv("GMAIL_ADDRESS")
    gmail_password = os.getenv("GMAIL_APP_PASSWORD")

    if not gmail_address or not gmail_password:
        print("⚠️ Gmail credentials not set. Skipping email delivery.")
        print("   Set GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"AgentPulse <{gmail_address}>"
    msg["To"] = to_email

    # Plain text version
    if text_content:
        msg.attach(MIMEText(text_content, "plain"))

    # HTML version
    msg.attach(MIMEText(html_content, "html"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(gmail_address, gmail_password)
            server.send_message(msg)
        print(f"📧 Email sent to {to_email}")
        return True
    except Exception as e:
        print(f"❌ Failed to send email to {to_email}: {e}")
        return False


def send_to_all_subscribers(subject: str, html_content: str, text_content: str = ""):
    """
    Send newsletter to all active subscribers.

    Returns:
        Dict with sent_count and failed_count
    """
    from db.database import get_connection

    conn = get_connection()
    try:
        subscribers = conn.execute(
            "SELECT email FROM subscribers WHERE active = 1"
        ).fetchall()
    finally:
        conn.close()

    sent = 0
    failed = 0

    for sub in subscribers:
        if send_newsletter_email(sub["email"], subject, html_content, text_content):
            sent += 1
        else:
            failed += 1

    print(f"📬 Newsletter delivery: {sent} sent, {failed} failed, {len(subscribers)} total subscribers")
    return {"sent_count": sent, "failed_count": failed, "total": len(subscribers)}
