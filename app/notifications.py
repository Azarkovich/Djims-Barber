# app/notifications.py
#
# Deux canaux de notification, avec fallback automatique :
# - SMS via Brevo (prioritaire si BREVO_API_KEY est défini et crédité)
# - Email SMTP (fallback client + recap admin)

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import sib_api_v3_sdk
from sib_api_v3_sdk.rest import ApiException


def send_sms(to_phone: str, message: str) -> bool:
    """Envoie un SMS via Brevo. Retourne True si succès, False sinon."""
    brevo_api_key = os.getenv("BREVO_API_KEY")
    sms_sender = os.getenv("SMS_SENDER", "Djims")

    if not brevo_api_key:
        print("[SMS] BREVO_API_KEY manquante — fallback email.")
        return False

    phone = to_phone.strip().replace(" ", "")
    if phone.startswith("0"):
        phone = "+33" + phone[1:]

    configuration = sib_api_v3_sdk.Configuration()
    configuration.api_key["api-key"] = brevo_api_key

    api = sib_api_v3_sdk.TransactionalSMSApi(
        sib_api_v3_sdk.ApiClient(configuration)
    )

    sms = sib_api_v3_sdk.SendTransacSms(
        sender=sms_sender,
        recipient=phone,
        content=message,
    )

    try:
        api.send_transac_sms(sms)
        print(f"[SMS] Envoyé à {phone}")
        return True
    except ApiException as e:
        print(f"[SMS] Erreur Brevo : {e} — fallback email.")
        return False


def send_email(to: str, subject: str, body: str) -> bool:
    """Envoie un email via SMTP. Retourne True si succès, False sinon."""
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", 587))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")

    if not smtp_user or not smtp_password:
        print("[EMAIL] Variables SMTP manquantes, email non envoyé.")
        return False

    msg = MIMEMultipart()
    msg["From"] = smtp_user
    msg["To"] = to
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.sendmail(smtp_user, to, msg.as_string())
        print(f"[EMAIL] Envoyé à {to}")
        return True
    except Exception as e:
        print(f"[EMAIL] Erreur d'envoi : {e}")
        return False


def notify_client(reservation, date_str: str, heure_str: str, message_type: str, email: str = None):
    """
    Notifie le client par SMS si Brevo est disponible,
    sinon par email si un email est fourni.
    """
    if message_type == "confirmation":
        sms_body = (
            f"Bonjour {reservation.first_name}, "
            f"votre RDV chez Mad Barber est confirmé "
            f"le {date_str} à {heure_str}. À bientôt !"
        )
        email_subject = "Confirmation de votre rendez-vous"
        email_body = (
            f"Bonjour {reservation.first_name},\n\n"
            f"Votre rendez-vous est confirmé le {date_str} à {heure_str}.\n\n"
            f"À bientôt,\nDjimmy"
        )
    else:
        sms_body = (
            f"Rappel Mad Barber : vous avez RDV demain "
            f"{date_str} à {heure_str}. À demain !"
        )
        email_subject = "Rappel — Votre rendez-vous demain"
        email_body = (
            f"Bonjour {reservation.first_name},\n\n"
            f"Rappel : vous avez rendez-vous demain {date_str} à {heure_str}.\n\n"
            f"À demain,\nDjimmy"
        )

    sms_ok = send_sms(reservation.phone, sms_body)

    if not sms_ok and email:
        send_email(email, email_subject, email_body)


def notify_new_reservation(reservation, slot, email: str = None):
    """
    Déclenché après chaque réservation :
    - SMS ou email de confirmation au client
    - Email de récap à Djimmy
    """
    date_str = slot.date.strftime("%d/%m/%Y")
    heure_str = slot.start_time.strftime("%H:%M")

    notify_client(reservation, date_str, heure_str, "confirmation", email)

    admin_email = os.getenv("ADMIN_EMAIL")
    if admin_email:
        send_email(
            to=admin_email,
            subject="Nouveau rendez-vous",
            body=(
                f"Nouveau rendez-vous :\n"
                f"Client : {reservation.first_name} {reservation.last_name}\n"
                f"Téléphone : {reservation.phone}\n"
                f"Date : {date_str} à {heure_str}"
            )
        )


def notify_reminder(reservation, slot):
    """Rappel J-1 envoyé au client. Déclenché par reminders.py chaque matin."""
    date_str = slot.date.strftime("%d/%m/%Y")
    heure_str = slot.start_time.strftime("%H:%M")
    notify_client(reservation, date_str, heure_str, "rappel")