# app/reminders.py

# Ce script est destiné à être exécuté chaque jour via un cron job :
# 0 8 * * * python -m app.reminders

from datetime import date, timedelta
from sqlmodel import Session, select

from app.database import engine
from app.models import Reservation, TimeSlot
from app.notifications import notify_reminder


def send_reminders():
    tomorrow = date.today() + timedelta(days=1)

    with Session(engine) as session:
        # Récupère tous les créneaux de demain
        slots_tomorrow = session.exec(
            select(TimeSlot).where(TimeSlot.date == tomorrow)
        ).all()

        slot_ids = [s.id for s in slots_tomorrow]
        if not slot_ids:
            print("[REMINDER] Aucun créneau demain.")
            return

        # Récupère les réservations associées dont le rappel n'a pas encore été envoyé
        reservations = session.exec(
            select(Reservation).where(
                Reservation.slot_id.in_(slot_ids),
                Reservation.reminder_sent == False
            )
        ).all()

        for reservation in reservations:
            slot = session.get(TimeSlot, reservation.slot_id)
            notify_reminder(reservation, slot)
            reservation.reminder_sent = True
            session.add(reservation)

        session.commit()
        print(f"[REMINDER] {len(reservations)} rappel(s) envoyé(s).")


if __name__ == "__main__":
    send_reminders()