# tests/test_auth.py

# Teste tout ce qui touche à l'authentification admin.

from fastapi.testclient import TestClient


# ─── REGISTER ────────────────────────────────────────────

def test_register_success(client: TestClient):
    """Un nouveau compte admin peut être créé."""
    r = client.post("/admin/register", json={
        "username": "nouveau_admin",
        "password": "motdepasse123"
    })
    assert r.status_code == 200
    assert r.json()["message"] == "Compte admin créé"


def test_register_duplicate(client: TestClient, admin):
    """On ne peut pas créer deux comptes avec le même username."""
    r = client.post("/admin/register", json={
        "username": "djimmy",  # déjà créé par la fixture admin
        "password": "autremotdepasse"
    })
    assert r.status_code == 400
    assert "déjà pris" in r.json()["detail"]


def test_register_closed_by_default(client: TestClient, monkeypatch):
    """Sans REGISTER_ENABLED explicite, la route register est fermée (fail-safe)."""
    monkeypatch.delenv("REGISTER_ENABLED", raising=False)
    r = client.post("/admin/register", json={
        "username": "intrus",
        "password": "motdepasse"
    })
    assert r.status_code == 403


# ─── LOGIN ───────────────────────────────────────────────

def test_login_success(client: TestClient, admin):
    """Un login correct retourne un token JWT."""
    r = client.post("/admin/login", data={
        "username": "djimmy",
        "password": "motdepasse"
    })
    assert r.status_code == 200
    data = r.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_wrong_password(client: TestClient, admin):
    """Un mauvais mot de passe retourne 401."""
    r = client.post("/admin/login", data={
        "username": "djimmy",
        "password": "mauvais_mdp"
    })
    assert r.status_code == 401
    assert "Identifiants incorrects" in r.json()["detail"]


def test_login_unknown_user(client: TestClient):
    """Un username inconnu retourne 401."""
    r = client.post("/admin/login", data={
        "username": "inconnu",
        "password": "motdepasse"
    })
    assert r.status_code == 401


# ─── PROTECTION DES ROUTES ADMIN ─────────────────────────

def test_protected_route_without_token(client: TestClient):
    """Une route admin sans token retourne 401."""
    r = client.get("/admin/slots")
    assert r.status_code == 401


def test_protected_route_with_invalid_token(client: TestClient):
    """Une route admin avec un token invalide retourne 401."""
    r = client.get("/admin/slots", headers={
        "Authorization": "Bearer token_completement_faux"
    })
    assert r.status_code == 401


def test_protected_route_with_valid_token(client: TestClient, auth_headers):
    """Une route admin avec un bon token retourne 200."""
    r = client.get("/admin/slots", headers=auth_headers)
    assert r.status_code == 200