# app/notifications.py

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")


def send_email(to: str, subject: str, body: str):
    """Envoie un email via SMTP. Silencieux en cas d'erreur (log à améliorer)."""
    if not SMTP_USER or not SMTP_PASSWORD:
        print("[NOTIF] Variables SMTP manquantes, email non envoyé.")
        return

    msg = MIMEMultipart()
    msg["From"] = SMTP_USER
    msg["To"] = to
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.sendmail(SMTP_USER, to, msg.as_string())
    except Exception as e:
        print(f"[NOTIF] Erreur d'envoi : {e}")


def notify_new_reservation(reservation, slot):
    """Email de confirmation au client + récapitulatif à l'admin."""
    date_str = slot.date.strftime("%d/%m/%Y")
    heure_str = slot.start_time.strftime("%H:%M")

    # Email client
    if reservation.email:
        send_email(
            to=reservation.email,
            subject="Confirmation de votre rendez-vous",
            body=(
                f"Bonjour {reservation.first_name},\n\n"
                f"Votre rendez-vous est confirmé le {date_str} à {heure_str}.\n\n"
                f"À bientôt,\nDjimmy"
            )
        )

    # Email admin
    if ADMIN_EMAIL:
        send_email(
            to=ADMIN_EMAIL,
            subject="Nouveau rendez-vous",
            body=(
                f"Nouveau rendez-vous :\n"
                f"Client : {reservation.first_name} {reservation.last_name}\n"
                f"Téléphone : {reservation.phone}\n"
                f"Date : {date_str} à {heure_str}"
            )
        )


def notify_reminder(reservation, slot):
    """Rappel J-1 envoyé au client."""
    date_str = slot.date.strftime("%d/%m/%Y")
    heure_str = slot.start_time.strftime("%H:%M")

    if reservation.email:
        send_email(
            to=reservation.email,
            subject="Rappel — Votre rendez-vous demain",
            body=(
                f"Bonjour {reservation.first_name},\n\n"
                f"Rappel : vous avez rendez-vous demain {date_str} à {heure_str}.\n\n"
                f"À demain,\nDjimmy"
            )
        )