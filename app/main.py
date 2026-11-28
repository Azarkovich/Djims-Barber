# app/main.py

import logging
import os
from contextlib import asynccontextmanager
from datetime import date, time
from typing import List, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlmodel import Session, select

from app.auth import create_access_token, get_current_admin, hash_password, verify_password
from app.database import create_db_and_tables, get_session
from app.models import Admin, Reservation, TimeSlot
from app.notifications import notify_new_reservation
from app.reminders import send_reminders


# Audit log — chaque action sensible est écrite dans audit.log
audit_logger = logging.getLogger("audit")
audit_logger.setLevel(logging.INFO)
handler = logging.FileHandler("audit.log")
handler.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
audit_logger.addHandler(handler)


# Rate limiting — identifie chaque client par son adresse IP
limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Démarrage
    create_db_and_tables()

    # Rate limiting actif par défaut. Seul le scan DAST en CI le désactive
    # (RATE_LIMIT_ENABLED=false), sinon ZAP ne reçoit que des 429 sur
    # /admin/login, /admin/register et /reservations. Le rate limiting
    # lui-même reste couvert par tests/test_security.py.
    limiter.enabled = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"

    scheduler = AsyncIOScheduler()
    scheduler.add_job(send_reminders, trigger="cron", hour=8, minute=0)
    scheduler.start()

    yield

    # Arrêt propre
    scheduler.shutdown()


app = FastAPI(title="Djims API", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


# CORS — en dev : localhost:5500, en prod : variable d'environnement CORS_ORIGIN
cors_origin = os.getenv("CORS_ORIGIN", "http://localhost:5500")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[cors_origin],
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


# Headers de sécurité sur chaque réponse
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    # CSP exclue sur /docs et /redoc — Swagger charge ses assets depuis cdn.jsdelivr.net
    docs_paths = ("/docs", "/redoc", "/openapi.json")
    if not any(request.url.path.startswith(p) for p in docs_paths):
        response.headers["Content-Security-Policy"] = "default-src 'self'"
    return response


# Schémas Pydantic
class TimeSlotCreate(BaseModel):
    date: date
    start_time: time
    end_time: time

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
    email: Optional[str] = None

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


# Auth admin

@app.post("/admin/register", tags=["Admin"])
@limiter.limit("2/minute")
def register_admin(request: Request, data: AdminCreate, session: Session = Depends(get_session)):
    # Fermé par défaut : la route ne s'ouvre que si REGISTER_ENABLED=true
    # est défini explicitement (fail-safe)
    if os.getenv("REGISTER_ENABLED", "false").lower() != "true":
        raise HTTPException(status_code=403, detail="Route désactivée")

    existing = session.exec(select(Admin).where(Admin.username == data.username)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Nom d'utilisateur déjà pris")

    admin = Admin(username=data.username, hashed_password=hash_password(data.password))
    session.add(admin)
    session.commit()

    audit_logger.info(f"REGISTER | username={data.username} | ip={request.client.host}")
    return {"message": "Compte admin créé"}


@app.post("/admin/login", tags=["Admin"])
@limiter.limit("5/minute")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(get_session)):
    """Authentification admin — retourne un JWT."""
    admin = session.exec(select(Admin).where(Admin.username == form.username)).first()

    if not admin or not verify_password(form.password, admin.hashed_password):
        audit_logger.info(f"LOGIN_FAILED | username={form.username} | ip={request.client.host}")
        raise HTTPException(status_code=401, detail="Identifiants incorrects")

    token = create_access_token(data={"sub": admin.username})
    audit_logger.info(f"LOGIN_OK | username={form.username} | ip={request.client.host}")
    return {"access_token": token, "token_type": "bearer"}


# Créneaux (admin)

@app.post("/admin/slots", tags=["Admin - Créneaux"])
def create_slot(
    request: Request,
    data: TimeSlotCreate,
    session: Session = Depends(get_session),
    current_admin: Admin = Depends(get_current_admin)
):
    """Crée un nouveau créneau (admin uniquement)."""
    # start_time / end_time sont validés par Pydantic : un format invalide
    # renvoie un 422 avant d'arriver ici (avant : ValueError non gérée, 500)
    start = data.start_time
    end = data.end_time

    if end <= start:
        raise HTTPException(status_code=400, detail="L'heure de fin doit être après l'heure de début")

    slot = TimeSlot(date=data.date, start_time=start, end_time=end)
    session.add(slot)
    session.commit()
    session.refresh(slot)

    audit_logger.info(f"SLOT_CREATED | date={data.date} {data.start_time}-{data.end_time} | admin={current_admin.username} | ip={request.client.host}")
    return slot


@app.delete("/admin/slots/{slot_id}", tags=["Admin - Créneaux"])
def delete_slot(
    slot_id: int,
    request: Request,
    session: Session = Depends(get_session),
    current_admin: Admin = Depends(get_current_admin)
):
    """Supprime un créneau (admin uniquement)."""
    slot = session.get(TimeSlot, slot_id)
    if not slot:
        raise HTTPException(status_code=404, detail="Créneau introuvable")

    session.delete(slot)
    session.commit()

    audit_logger.info(f"SLOT_DELETED | slot_id={slot_id} | admin={current_admin.username} | ip={request.client.host}")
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
    request: Request,
    session: Session = Depends(get_session),
    current_admin: Admin = Depends(get_current_admin)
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

    audit_logger.info(f"RESERVATION_CANCELLED | reservation_id={reservation_id} | admin={current_admin.username} | ip={request.client.host}")
    return {"message": "Réservation annulée, créneau remis disponible"}


# Routes publiques (clients)

@app.get("/slots", tags=["Public"], response_model=List[TimeSlotRead])
def list_available_slots(session: Session = Depends(get_session)):
    """Liste les créneaux disponibles (vue client)."""
    return session.exec(
        select(TimeSlot)
        .where(TimeSlot.is_available == True)
        .where(TimeSlot.date >= date.today())
        .order_by(TimeSlot.date, TimeSlot.start_time)
    ).all()


@app.post("/reservations", tags=["Public"], status_code=201)
@limiter.limit("3/minute")
def create_reservation(
    request: Request,
    data: ReservationCreate,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session)
):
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

    slot.is_available = False
    session.add(slot)
    session.add(reservation)
    session.commit()
    session.refresh(reservation)

    background_tasks.add_task(notify_new_reservation, reservation, slot, data.email)

    audit_logger.info(f"RESERVATION_CREATED | slot_id={data.slot_id} | client={data.first_name} {data.last_name} | ip={request.client.host}")
    return {"message": "Réservation confirmée", "reservation_id": reservation.id}