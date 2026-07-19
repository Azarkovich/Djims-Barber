# app/models.py


# ----- IMPORTS -----
from datetime   import datetime, date, time
from typing     import Optional
from sqlmodel   import SQLModel, Field


class Admin(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str
    hashed_password: str  # jamais le mot de passe en clair
    created_at: datetime = Field(default_factory=datetime.utcnow)


class TimeSlot(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    date: date
    start_time: time
    end_time: time
    is_available: bool = True  # False dès qu'un client réserve
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Reservation(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    slot_id: int = Field(foreign_key="timeslot.id")  # lien vers le créneau
    first_name: str
    last_name: str
    phone: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    reminder_sent: bool = False  # passera à True après l'envoi du rappel J-1