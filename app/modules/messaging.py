import os
import re
import smtplib
from email.message import EmailMessage
from typing import Tuple
import requests
from dotenv import load_dotenv
from app.database.connection import PROJECT_ROOT, get_connection

load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

SMTP_EMAIL = os.getenv("SMTP_EMAIL")
SMTP_APP_PASSWORD = os.getenv("SMTP_APP_PASSWORD")
TEXTBEE_API_KEY = os.getenv("TEXTBEE_API_KEY")
TEXTBEE_DEVICE_ID = os.getenv("TEXTBEE_DEVICE_ID")

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def log_message_to_db(user_id: int, recipient: str, subject: str, body: str, status: str) -> None:
    """Saves Email/SMS delivery history (including message body) into email_logs."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO email_logs (user_id, recipient, subject, body, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, recipient, subject, body, status),
        )
        conn.commit()


def _safe_log_message(
    user_id: int, recipient: str, subject: str, body: str, status: str
) -> bool:
    """Logs delivery history without ever raising on database errors."""
    try:
        log_message_to_db(user_id, recipient, subject, body, status)
        return True
    except Exception:
        return False


def get_user_message_logs(user_id: int) -> list:
    """Fetches Email/SMS logs for the logged-in user."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT recipient, subject, body, status, datetime(sent_at, 'localtime') AS sent_at
            FROM email_logs
            WHERE user_id = ?
            ORDER BY id DESC
            """,
            (user_id,),
        )
        return cursor.fetchall()


def send_email(user_id: int, recipient: str, subject: str, body: str) -> Tuple[bool, str]:
    """Sends an email via Gmail SMTP and logs the result to SQLite."""
    if not SMTP_EMAIL or not SMTP_APP_PASSWORD:
        return False, "Missing SMTP credentials. Please check your .env file."

    recipient = (recipient or "").strip()
    subject = (subject or "").strip() or "(No Subject)"

    if not EMAIL_REGEX.fullmatch(recipient):
        return False, "Please enter a valid recipient email address."

    if not body or not body.strip():
        return False, "Message body cannot be empty."

    try:
        msg = EmailMessage()
        msg.set_content(body)
        msg["Subject"] = subject
        msg["From"] = SMTP_EMAIL
        msg["To"] = recipient

        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
            smtp.login(SMTP_EMAIL, SMTP_APP_PASSWORD)
            smtp.send_message(msg)
    except Exception as e:
        _safe_log_message(user_id, recipient, subject, body, "FAILED (Email)")
        return False, f"Email failed: {str(e)}"

    logged = _safe_log_message(user_id, recipient, subject, body, "SENT (Email)")
    if logged:
        return True, "Email sent and logged successfully!"
    return True, "Email sent successfully (warning: could not save delivery log)."


def send_sms(user_id: int, phone_number: str, message: str) -> Tuple[bool, str]:
    """Sends an SMS via TextBee Android Gateway API and logs the result to SQLite."""
    if not TEXTBEE_API_KEY or not TEXTBEE_DEVICE_ID:
        return False, "Missing TextBee credentials. Please check your .env file."

    if not message or not message.strip():
        return False, "Message body cannot be empty."

    clean_num = re.sub(r"[\s\-()]", "", (phone_number or "").strip())
    if clean_num.startswith("09") and len(clean_num) == 11 and clean_num.isascii() and clean_num.isdigit():
        clean_num = "+63" + clean_num[1:]
    elif not re.fullmatch(r"\+\d{10,15}", clean_num, re.ASCII):
        return False, "Enter a valid 11-digit PH number (e.g., 09171234567) or international format (e.g., +639171234567)."

    try:
        url = f"https://api.textbee.dev/api/v1/gateway/devices/{TEXTBEE_DEVICE_ID}/send-sms"
        headers = {"x-api-key": TEXTBEE_API_KEY}
        payload = {
            "recipients": [clean_num],
            "message": message,
        }

        response = requests.post(url, json=payload, headers=headers, timeout=15)
        response.raise_for_status()
    except Exception as e:
        _safe_log_message(user_id, clean_num, "[SMS Message]", message, "FAILED (SMS)")
        return False, f"SMS failed: {str(e)}"

    logged = _safe_log_message(user_id, clean_num, "[SMS Message]", message, "SENT (SMS)")
    if logged:
        return True, "SMS queued to your phone via TextBee and logged!"
    return True, "SMS queued to your phone via TextBee (warning: could not save delivery log)."