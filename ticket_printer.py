import hashlib
import os
import smtplib
import sqlite3
from email.message import EmailMessage
from pathlib import Path

import qrcode


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "students.db"
TICKETS_DIR = BASE_DIR / "tickets"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587


def normalize_email(email):
    return email.strip().lower()


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                student_id TEXT NOT NULL,
                email TEXT NOT NULL,
                unique_id TEXT UNIQUE,
                qr_path TEXT,
                email_sent INTEGER NOT NULL DEFAULT 0
            )
            """
        )

        cursor.execute("PRAGMA table_info(students)")
        columns = {row[1] for row in cursor.fetchall()}

        if "email_sent" not in columns:
            cursor.execute(
                "ALTER TABLE students ADD COLUMN email_sent INTEGER NOT NULL DEFAULT 0"
            )

        cursor.execute(
            """
            SELECT email, COUNT(*)
            FROM students
            GROUP BY email COLLATE NOCASE
            HAVING COUNT(*) > 1
            """
        )
        duplicate_emails = cursor.fetchall()
        if duplicate_emails:
            raise RuntimeError(
                "Duplicate emails already exist in students.db. "
                "Remove the duplicates once, then run the program again."
            )

        cursor.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_students_email_unique
            ON students(email COLLATE NOCASE)
            """
        )
        conn.commit()


def hasher(name, student_id):
    combined = name.strip().lower() + "|" + student_id.strip()
    return hashlib.sha256(combined.encode()).hexdigest()[:12]


def ticket_printer(unique_id):
    TICKETS_DIR.mkdir(exist_ok=True)
    file_path = TICKETS_DIR / f"{unique_id}.png"
    img = qrcode.make(unique_id)
    img.save(file_path)
    return str(file_path)


def save_to_db(name, student_id, email, unique_id, qr_path):
    normalized_email = normalize_email(email)
    try:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO students (name, student_id, email, unique_id, qr_path, email_sent)
                VALUES (?, ?, ?, ?, ?, 0)
                """,
                (name, student_id, normalized_email, unique_id, qr_path),
            )
            conn.commit()
        print("\nSaved to database successfully!")
        return True
    except sqlite3.IntegrityError:
        print("\nThis email address or generated ID already exists!")
        return False


def was_email_already_sent(email):
    normalized_email = normalize_email(email)
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT email_sent FROM students WHERE email = ? COLLATE NOCASE",
            (normalized_email,),
        )
        row = cursor.fetchone()
    return bool(row and row[0])


def mark_email_sent(email):
    normalized_email = normalize_email(email)
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE students
            SET email_sent = 1
            WHERE email = ? COLLATE NOCASE
            """,
            (normalized_email,),
        )
        conn.commit()


def create_email_body(name, unique_id):
    return f"""Hello {name},

Your registration was successful!

Your Unique ID: {unique_id}

Please find your QR code attached. You will need it for verification.

Thank you!
"""


def send_email(to_email, name, unique_id, qr_path):
    sender_email = os.getenv("QR_SENDER_EMAIL")
    sender_password = os.getenv("QR_SENDER_PASSWORD")
    normalized_email = normalize_email(to_email)

    if not sender_email or not sender_password:
        print(
            "\nEmail skipped: set QR_SENDER_EMAIL and QR_SENDER_PASSWORD "
            "environment variables to enable sending."
        )
        return False

    if was_email_already_sent(normalized_email):
        print("\nEmail already sent before. Skipping resend.")
        return False

    msg = EmailMessage()
    msg["Subject"] = "Your QR Ticket"
    msg["From"] = sender_email
    msg["To"] = normalized_email
    msg.set_content(create_email_body(name, unique_id))

    with open(qr_path, "rb") as file_obj:
        file_data = file_obj.read()
        file_name = os.path.basename(qr_path)

    msg.add_attachment(file_data, maintype="image", subtype="png", filename=file_name)

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            smtp.login(sender_email, sender_password)
            smtp.send_message(msg)

        mark_email_sent(normalized_email)
        print("Email sent successfully!")
        return True

    except Exception as exc:
        print(f"\nEmail failed: {exc}")
        return False


def delete_user_full(unique_id):
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT qr_path FROM students WHERE unique_id = ?",
            (unique_id,),
        )
        result = cursor.fetchone()

        if result:
            qr_path = result[0]

            if qr_path and os.path.exists(qr_path):
                os.remove(qr_path)

            cursor.execute(
                "DELETE FROM students WHERE unique_id = ?",
                (unique_id,),
            )
            conn.commit()
            print("User and QR code deleted!")
        else:
            print("User not found.")


def main():
    init_db()

    print("=== Student QR Registration System ===")

    name = input("Enter your name: ").strip()
    student_id = input("Enter your student ID: ").strip()
    email = normalize_email(input("Enter your email: "))

    if not name or not student_id or not email:
        print("\nInvalid input! All fields are required.")
        return

    unique_id = hasher(name, student_id)
    qr_path = ticket_printer(unique_id)
    success = save_to_db(name, student_id, email, unique_id, qr_path)

    if success:
        send_email(email, name, unique_id, qr_path)

    print(f"\nYour Unique ID: {unique_id}")
    print(f"QR Code saved at: {qr_path}")


if __name__ == "__main__":
    main()
