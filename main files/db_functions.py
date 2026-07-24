"""
Shared DB connection, auth helpers, and activity logging.
Every module (pet_management, search_menu, vaccinations, adoption_transaction,
module6_analytics, main_file) imports from HERE, never from main_file.
This is what breaks the old circular import.
"""

import sqlite3
import hashlib
import os
import random
import re
import smtplib
import bcrypt
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from dotenv import load_dotenv
from rich.panel import Panel

from ui import console

# import mysql.connector   # pip install mysql-connector-python

load_dotenv()


DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "petadoption.db")
DB_NAME = os.path.normpath(DB_NAME)

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = os.getenv("SENDER_EMAIL")
SENDER_PASSWORD = os.getenv("SENDER_PASSWORD")

ROLE_PERMISSIONS = {
    "admin": [1, 2, 3, 4, 5, 6],
    "adopter": [1, 2, 3, 4, 5],
}

OTP_LENGTH = 6
OTP_VALIDITY_MINUTES = 5
OTP_MAX_ATTEMPTS = 3

BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")

EMAIL_PATTERN = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
SPECIAL_CHAR_PATTERN = re.compile(r"[!@#$%^&*()\-_=+\[\]{}|;:'\",.<>/?`~\\]")

# Shared condition for "actually available" - a pet only counts if its
# status says Available AND its health status isn't a medical-ineligibility
# flag, so listings stay correct even if the two ever fall out of sync.
AVAILABLE_SQL = (
    "Adoption_Status = 'Available' "
    "AND (Health_Status IS NULL OR Health_Status NOT LIKE 'Medically Ineligible%')"
)


def get_connection():
    return sqlite3.connect(DB_NAME)


# To switch to MySQL: swap get_connection() for the one below, uncomment
# the mysql.connector import above, and change every "?" placeholder in
# every query to "%s" (mysql.connector's style instead of sqlite3's).

# def get_connection():
#     return mysql.connector.connect(
#         host="localhost",
#         user="root",
#         password="your_mysql_password",
#         database="petadoption",
#     )


def hash_password(password):
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password, hashed):
    if not password or not hashed:
        return False

    if hashed.startswith(BCRYPT_PREFIXES):
        try:
            return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
        except (ValueError, TypeError):
            return False

    # Legacy SHA-256 hash from before the bcrypt switch. Still verified so
    # existing accounts keep working; login() upgrades it to bcrypt on the
    # next successful sign-in.
    return hashlib.sha256(password.encode()).hexdigest() == hashed


def needs_rehash(hashed):
    return not (hashed or "").startswith(BCRYPT_PREFIXES)


def is_valid_email(email):
    return bool(email) and bool(EMAIL_PATTERN.match(email.strip()))


def is_valid_phone(phone):
    return phone.isdigit() and len(phone) == 10


def is_strong_password(password):
    """Returns (True, "") if `password` satisfies every strength rule,
    otherwise (False, "reason for failure")."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter."
    if not re.search(r"[0-9]", password):
        return False, "Password must contain at least one number."
    if not SPECIAL_CHAR_PATTERN.search(password):
        return False, "Password must contain at least one special character."
    return True, ""


def is_valid_username(username):
    return bool(re.fullmatch(r"[A-Za-z0-9_]{3,20}", username))


def is_medically_ineligible(health_status):
    return bool(health_status) and health_status.startswith("Medically Ineligible")


def get_non_empty_input(prompt):
    label = prompt.strip().rstrip(":").strip()
    while True:
        value = console.input(f"[bold khaki3]{label}:[/bold khaki3] ").strip()
        if value:
            return value
        console.print("[bold red3]✘ This field can't be empty.[/bold red3]")


def pause():
    console.input("\n[grey58]Press Enter to continue...[/grey58]")


def generate_code():
    return "".join(str(random.randint(0, 9)) for _ in range(OTP_LENGTH))


def send_verification_email(to_email, code):

    if not SENDER_EMAIL or not SENDER_PASSWORD:
        print(
            "Email not sent: SENDER_EMAIL / SENDER_PASSWORD are not set. "
            "Copy .env.example to .env and fill in your SMTP credentials."
        )
        return

    message = MIMEText(
        f"Your verification code is: {code}\n"
        f"This code expires in {OTP_VALIDITY_MINUTES} minutes."
    )
    message["Subject"] = "Pet Adoption System - Verification Code"
    message["From"] = SENDER_EMAIL
    message["To"] = to_email

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=10) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, to_email, message.as_string())
        print(f"Verification code sent to {to_email}.")
    except Exception as e:
        print(f"Could not send email ({e}).")


def log_notification(recipient, channel, subject, status):
    """Records every notification attempt to Notification_Log for
    auditing. Never raises, so a logging failure can't take down the
    notification it's trying to record."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO Notification_Log (Recipient, Channel, Subject, Status) VALUES (?, ?, ?, ?)",
            (recipient, channel, subject, status),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def send_email(to_email, subject, text_body, html_body=None, attachment_path=None, attachment_name=None):
    """General-purpose email sender used by every module that needs to
    email something (reports, receipts, reminders). Supports a plain-text
    body, an optional HTML alternative, and an optional single file
    attachment (e.g. a generated PDF report).

    Returns True if the email was sent, False otherwise (missing SMTP
    config, missing recipient, or a send error - all non-fatal)."""

    if not to_email:
        print("No recipient email on file - email not sent.")
        return False

    if not SENDER_EMAIL or not SENDER_PASSWORD:
        print(
            "Email not sent: SENDER_EMAIL / SENDER_PASSWORD are not set. "
            "Copy .env.example to .env and fill in your SMTP credentials."
        )
        log_notification(to_email, "email", subject, "failed: SMTP not configured")
        return False

    if html_body or attachment_path:
        message = MIMEMultipart("mixed")
        body_container = MIMEMultipart("alternative") if html_body else None
        if body_container:
            body_container.attach(MIMEText(text_body, "plain"))
            body_container.attach(MIMEText(html_body, "html"))
            message.attach(body_container)
        else:
            message.attach(MIMEText(text_body, "plain"))
    else:
        message = MIMEText(text_body)

    message["Subject"] = subject
    message["From"] = SENDER_EMAIL
    message["To"] = to_email

    if attachment_path:
        try:
            with open(attachment_path, "rb") as f:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(f.read())
            encoders.encode_base64(part)
            name = attachment_name or os.path.basename(attachment_path)
            part.add_header("Content-Disposition", f'attachment; filename="{name}"')
            message.attach(part)
        except OSError as e:
            print(f"Could not attach file ({e}). Sending email without attachment.")

    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=10) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, to_email, message.as_string())
        print(f"Email sent to {to_email}.")
        log_notification(to_email, "email", subject, "sent")
        return True
    except Exception as e:
        print(f"Could not send email ({e}).")
        log_notification(to_email, "email", subject, f"failed: {e}")
        return False


def verify_with_otp(email):
    """Sends a verification code to `email` and walks the user through a
    numbered menu to enter it, request a fresh one, or cancel - so a resend
    never requires retyping anything else. Returns True once the right code
    is entered, False on cancel, expiry, or too many wrong attempts."""
    code = generate_code()
    expiry_time = datetime.now() + timedelta(minutes=OTP_VALIDITY_MINUTES)
    send_verification_email(email, code)
    console.print(f"[cyan]OTP expires in {OTP_VALIDITY_MINUTES} minutes.[/cyan]")
    attempts = 0

    while True:
        remaining = expiry_time - datetime.now()
        if remaining.total_seconds() <= 0:
            console.print("[bold red]OTP has expired.[/bold red]")
            return False
        secs_left = int(remaining.total_seconds())
        mins, secs = divmod(secs_left, 60)

        # green while there's plenty of time, yellow as it gets tight,
        # red in the final stretch - same thresholds as the OTP menu's colors
        color = "green" if secs_left > 60 else ("yellow" if secs_left > 20 else "red")
        console.print(Panel(
            f"[bold]Time remaining:  {mins:02d}:{secs:02d}[/bold]\n\n"
            "1. Enter OTP\n2. Resend OTP\n3. Cancel",
            title="EMAIL VERIFICATION", border_style=color, expand=False,
        ))
        choice = input("Enter Choice : ").strip()

        if choice == "1":
            entered = input("Enter OTP : ").strip()

            if entered == code:
                console.print("[bold green]Email Verified Successfully.[/bold green]\n")
                return True

            attempts += 1
            remaining_attempts = OTP_MAX_ATTEMPTS - attempts
            if remaining_attempts > 0:
                console.print(f"[yellow]Incorrect OTP. Attempts Remaining : {remaining_attempts}[/yellow]")
            else:
                console.print("[bold red]Maximum attempts exceeded.[/bold red]")
                return False

        elif choice == "2":
            code = generate_code()
            expiry_time = datetime.now() + timedelta(minutes=OTP_VALIDITY_MINUTES)
            send_verification_email(email, code)
            console.print(f"[cyan]A new OTP has been sent. It expires in {OTP_VALIDITY_MINUTES} minutes.[/cyan]")

        elif choice == "3":
            console.print("[yellow]Verification Cancelled.[/yellow]")
            return False

        else:
            console.print("[red]Invalid Choice.[/red]")


def log_activity(username, role, action):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO Activity_log (Username, Role, Action) VALUES (?, ?, ?)",
        (username, role, action),
    )
    conn.commit()
    conn.close()


def table_name(role):
    return "Administrators" if role == "admin" else "Adopters"


def id_column(role):
    return "Admin_Id" if role == "admin" else "Adopter_Id"


def find_user(identifier, role):

    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        f"SELECT * FROM {table_name(role)} WHERE Username = ? OR Email = ?",
        (identifier, identifier),
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


def username_or_email_exists(username, email):
    conn = get_connection()
    cur = conn.cursor()
    for table in ("Adopters", "Administrators"):
        cur.execute(
            f"SELECT 1 FROM {table} WHERE Username = ? OR Email = ?",
            (username, email),
        )
        if cur.fetchone():
            conn.close()
            return True
    conn.close()
    return False


def email_exists(email):
    conn = get_connection()
    cur = conn.cursor()
    for table in ("Adopters", "Administrators"):
        cur.execute(f"SELECT 1 FROM {table} WHERE Email = ?", (email,))
        if cur.fetchone():
            conn.close()
            return True
    conn.close()
    return False


def username_exists(username):
    conn = get_connection()
    cur = conn.cursor()
    for table in ("Adopters", "Administrators"):
        cur.execute(f"SELECT 1 FROM {table} WHERE Username = ?", (username,))
        if cur.fetchone():
            conn.close()
            return True
    conn.close()
    return False


def phone_exists(phone):
    conn = get_connection()
    cur = conn.cursor()
    for table in ("Adopters", "Administrators"):
        cur.execute(f"SELECT 1 FROM {table} WHERE Phone = ?", (phone,))
        if cur.fetchone():
            conn.close()
            return True
    conn.close()
    return False


def check_access(role, module_number):
    return module_number in ROLE_PERMISSIONS.get(role, [])


def get_menu(role):
    return ROLE_PERMISSIONS.get(role, [])
