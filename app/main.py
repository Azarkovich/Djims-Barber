# app/main.py


# ----- IMPORTS ----- 
from datetime import date, time
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import create_db_and_tables, get_session
from app.models import Admin, TimeSlot, Reservation
from app.auth import hash_password, verify_password, create_access_token, get_current_admin
from app.notifications import notify_new_reservation

app = FastAPI(title="Djims API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # À restreindre en production
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    create_db_and_tables()


# ─────────────────────────────────────────────
# Schémas Pydantic (validation des entrées/sorties)
# ─────────────────────────────────────────────

class TimeSlotCreate(BaseModel):
    date: date
    start_time: str  # format "HH:MM"
    end_time: str


class TimeSlotRead(BaseModel):
    id: int
    date: date
    start_time: time  
    end_time: time   
    is_available: bool

    
class ReservationCreate(BaseModel):
    slot_id: int
    first_name: str
    last_name: str
    phone: str
    email: Optional[str] = None  # optionnel pour les notifications

class ReservationRead(BaseModel):
    id: int
    slot_id: int
    first_name: str
    last_name: str
    phone: str
    reminder_sent: bool

class AdminCreate(BaseModel):
    username: str
    password: str


# ─────────────────────────────────────────────
# Auth admin
# ─────────────────────────────────────────────

@app.post("/admin/register", tags=["Admin"])
def register_admin(data: AdminCreate, session: Session = Depends(get_session)):
    """Création du compte admin (à désactiver après premier usage)."""
    existing = session.exec(select(Admin).where(Admin.username == data.username)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Nom d'utilisateur déjà pris")

    admin = Admin(username=data.username, hashed_password=hash_password(data.password))
    session.add(admin)
    session.commit()
    return {"message": "Compte admin créé"}


@app.post("/admin/login", tags=["Admin"])
def login(form: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(get_session)):
    """Authentification admin, retourne un JWT."""
    admin = session.exec(select(Admin).where(Admin.username == form.username)).first()
    if not admin or not verify_password(form.password, admin.hashed_password):
        raise HTTPException(status_code=401, detail="Identifiants incorrects")

    token = create_access_token(data={"sub": admin.username})
    return {"access_token": token, "token_type": "bearer"}


# ─────────────────────────────────────────────
# Créneaux (admin)
# ─────────────────────────────────────────────

@app.post("/admin/slots", tags=["Admin - Créneaux"])
def create_slot(
    data: TimeSlotCreate,
    session: Session = Depends(get_session),
    _: Admin = Depends(get_current_admin)
):
    """Crée un nouveau créneau (admin uniquement)."""
    from datetime import time
    start = time.fromisoformat(data.start_time)
    end = time.fromisoformat(data.end_time)

    if end <= start:
        raise HTTPException(status_code=400, detail="L'heure de fin doit être après l'heure de début")

    slot = TimeSlot(date=data.date, start_time=start, end_time=end)
    session.add(slot)
    session.commit()
    session.refresh(slot)
    return slot


@app.delete("/admin/slots/{slot_id}", tags=["Admin - Créneaux"])
def delete_slot(
    slot_id: int,
    session: Session = Depends(get_session),
    _: Admin = Depends(get_current_admin)
):
    """Supprime un créneau (admin uniquement)."""
    slot = session.get(TimeSlot, slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Créneau introuvable")

    session.delete(slot)
    session.commit()
    return {"message": "Créneau supprimé"}


@app.get("/admin/slots", tags=["Admin - Créneaux"], response_model=List[TimeSlotRead])
def list_all_slots(
    session: Session = Depends(get_session),
    _: Admin = Depends(get_current_admin)
):
    """Liste tous les créneaux (disponibles et réservés)."""
    return session.exec(select(TimeSlot).order_by(TimeSlot.date, TimeSlot.start_time)).all()


@app.get("/admin/reservations", tags=["Admin - Réservations"], response_model=List[ReservationRead])
def list_reservations(
    session: Session = Depends(get_session),
    _: Admin = Depends(get_current_admin)
):
    """Liste toutes les réservations."""
    return session.exec(select(Reservation).order_by(Reservation.created_at.desc())).all()


@app.delete("/admin/reservations/{reservation_id}", tags=["Admin - Réservations"])
def cancel_reservation(
    reservation_id: int,
    session: Session = Depends(get_session),
    _: Admin = Depends(get_current_admin)
):
    """Annule une réservation et remet le créneau disponible."""
    reservation = session.get(Reservation, reservation_id)
    if not reservation:
        raise HTTPException(status_code=404, detail="Réservation introuvable")

    slot = session.get(TimeSlot, reservation.slot_id)
    if slot:
        slot.is_available = True
        session.add(slot)

    session.delete(reservation)
    session.commit()
    return {"message": "Réservation annulée, créneau remis disponible"}


# ─────────────────────────────────────────────
# Routes publiques (clients)
# ─────────────────────────────────────────────

@app.get("/slots", tags=["Public"], response_model=List[TimeSlotRead])
def list_available_slots(session: Session = Depends(get_session)):
    """Liste les créneaux disponibles (vue client)."""
    slots = session.exec(
        select(TimeSlot)
        .where(TimeSlot.is_available == True)
        .where(TimeSlot.date >= date.today())
        .order_by(TimeSlot.date, TimeSlot.start_time)
    ).all()
    return slots


@app.post("/reservations", tags=["Public"], status_code=201)
def create_reservation(data: ReservationCreate, session: Session = Depends(get_session)):
    """Réserve un créneau disponible."""
    slot = session.get(TimeSlot, data.slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Créneau introuvable")
    if not slot.is_available:
        raise HTTPException(status_code=409, detail="Ce créneau est déjà pris")

    reservation = Reservation(
        slot_id=data.slot_id,
        first_name=data.first_name.strip(),
        last_name=data.last_name.strip(),
        phone=data.phone.strip(),
    )

    # Stocke l'email temporairement pour la notif (sans le persister)
    reservation_with_email = reservation
    reservation_with_email.__dict__["email"] = data.email

    slot.is_available = False
    session.add(slot)
    session.add(reservation)
    session.commit()
    session.refresh(reservation)

    notify_new_reservation(reservation_with_email, slot)

    return {"message": "Réservation confirmée", "reservation_id": reservation.id}