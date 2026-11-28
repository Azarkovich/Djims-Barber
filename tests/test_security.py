# tests/test_security.py

# Teste les couches de sécurité : headers, CORS, rate limiting.

from fastapi.testclient import TestClient


# ─── HEADERS DE SÉCURITÉ ─────────────────────────────────
# Chaque réponse doit contenir ces headers, quelle que soit la route.

def test_security_header_x_frame_options(client: TestClient):
    """X-Frame-Options doit être présent et valoir DENY."""
    r = client.get("/slots")
    assert r.headers.get("x-frame-options") == "DENY"


def test_security_header_content_type_options(client: TestClient):
    """X-Content-Type-Options doit être nosniff."""
    r = client.get("/slots")
    assert r.headers.get("x-content-type-options") == "nosniff"


def test_security_header_csp(client: TestClient):
    """Content-Security-Policy doit être présent."""
    r = client.get("/slots")
    assert "content-security-policy" in r.headers


def test_security_header_hsts(client: TestClient):
    """Strict-Transport-Security doit être présent."""
    r = client.get("/slots")
    assert "strict-transport-security" in r.headers


def test_security_header_referrer_policy(client: TestClient):
    """Referrer-Policy doit être présent."""
    r = client.get("/slots")
    assert "referrer-policy" in r.headers


def test_security_header_corp(client: TestClient):
    """Cross-Origin-Resource-Policy doit valoir same-origin (alerte ZAP 90004)."""
    r = client.get("/slots")
    assert r.headers.get("cross-origin-resource-policy") == "same-origin"


def test_all_security_headers_on_admin_route(client: TestClient, auth_headers):
    """Les headers de sécurité sont aussi présents sur les routes admin."""
    r = client.get("/admin/slots", headers=auth_headers)
    assert r.headers.get("x-frame-options") == "DENY"
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert "content-security-policy" in r.headers


# ─── RATE LIMITING ───────────────────────────────────────

def test_rate_limit_login(client: TestClient, admin):
    """Après 5 tentatives de login en une minute, on reçoit 429."""
    for _ in range(5):
        client.post("/admin/login", data={
            "username": "djimmy",
            "password": "mauvais_mdp"
        })

    # La 6ème tentative doit être bloquée
    r = client.post("/admin/login", data={
        "username": "djimmy",
        "password": "mauvais_mdp"
    })
    assert r.status_code == 429


def test_rate_limit_reservations(client: TestClient, auth_headers):
    """Après 3 réservations en une minute, on reçoit 429."""
    # Crée 4 créneaux
    slot_ids = []
    for i in range(4):
        r = client.post("/admin/slots", json={
            "date": f"2027-0{i+1}-10",
            "start_time": "10:00",
            "end_time": "11:00"
        }, headers=auth_headers)
        slot_ids.append(r.json()["id"])

    # 3 réservations passent
    for i in range(3):
        client.post("/reservations", json={
            "slot_id": slot_ids[i],
            "first_name": "Jean",
            "last_name": "Dupont",
            "phone": "0612345678"
        })

    # La 4ème est bloquée
    r = client.post("/reservations", json={
        "slot_id": slot_ids[3],
        "first_name": "Jean",
        "last_name": "Dupont",
        "phone": "0612345678"
    })
    assert r.status_code == 429


# ─── AUTHENTIFICATION ────────────────────────────────────

def test_expired_token_rejected(client: TestClient):
    """Un token expiré doit être rejeté."""
    from datetime import timedelta
    from app.auth import create_access_token

    expired_token = create_access_token(
        data={"sub": "djimmy"},
        expires_delta=timedelta(seconds=-1)  # déjà expiré
    )
    r = client.get("/admin/slots", headers={
        "Authorization": f"Bearer {expired_token}"
    })
    assert r.status_code == 401


def test_tampered_token_rejected(client: TestClient):
    """Un token dont la signature a été modifiée doit être rejeté."""
    r = client.get("/admin/slots", headers={
        "Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJoYWNrZXIifQ.signature_falsifiee"
    })
    assert r.status_code == 401