# tests/conftest.py

import os
import pytest

os.environ["SECRET_KEY"] = "cle_de_test_suffisamment_longue_pour_jwt"
os.environ["DATABASE_URL"] = "sqlite://"
# La route register est fermée par défaut, les tests l'ouvrent explicitement
os.environ["REGISTER_ENABLED"] = "true"

from sqlmodel import SQLModel, Session, create_engine
from sqlmodel.pool import StaticPool
from fastapi.testclient import TestClient

from app.main import app, limiter
from app.database import get_session
from app.models import Admin
from app.auth import hash_password, create_access_token


# ─── RESET DU RATE LIMITER ───────────────────────────────
# autouse=True : s'exécute automatiquement avant/après chaque test.
# Sans ça, l'état du limiter persiste entre les tests et cause des faux 429.
@pytest.fixture(autouse=True)
def reset_rate_limiter():
    yield
    limiter._storage.reset()


# ─── BASE DE DONNÉES DE TEST ─────────────────────────────
@pytest.fixture(name="session")
def session_fixture():
    """Base SQLite en mémoire, isolée pour chaque test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    SQLModel.metadata.drop_all(engine)


# ─── CLIENT HTTP DE TEST ─────────────────────────────────
@pytest.fixture(name="client")
def client_fixture(session: Session):
    """Client HTTP qui utilise la base de test."""
    def override_get_session():
        yield session

    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


# ─── ADMIN DE TEST ───────────────────────────────────────
@pytest.fixture(name="admin")
def admin_fixture(session: Session):
    """Admin inséré directement en base pour les tests."""
    admin = Admin(username="djimmy", hashed_password=hash_password("motdepasse"))
    session.add(admin)
    session.commit()
    session.refresh(admin)
    return admin


# ─── TOKEN JWT DE TEST ───────────────────────────────────
@pytest.fixture(name="token")
def token_fixture(admin: Admin):
    return create_access_token(data={"sub": admin.username})


# ─── HEADER D'AUTH ───────────────────────────────────────
@pytest.fixture(name="auth_headers")
def auth_headers_fixture(token: str):
    return {"Authorization": f"Bearer {token}"}