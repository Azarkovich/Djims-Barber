# tests/test_slots.py

# Teste la gestion des créneaux (création, liste, suppression).

from fastapi.testclient import TestClient


SLOT_VALIDE = {
    "date": "2027-06-10",
    "start_time": "10:00",
    "end_time": "11:00"
}


# ─── CRÉATION ────────────────────────────────────────────

def test_create_slot_success(client: TestClient, auth_headers):
    """L'admin peut créer un créneau valide."""
    r = client.post("/admin/slots", json=SLOT_VALIDE, headers=auth_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["date"] == "2027-06-10"
    assert data["is_available"] is True


def test_create_slot_requires_auth(client: TestClient):
    """Créer un créneau sans token retourne 401."""
    r = client.post("/admin/slots", json=SLOT_VALIDE)
    assert r.status_code == 401


def test_create_slot_invalid_times(client: TestClient, auth_headers):
    """L'heure de fin avant l'heure de début retourne 400."""
    r = client.post("/admin/slots", json={
        "date": "2027-06-10",
        "start_time": "11:00",
        "end_time": "10:00"  # fin avant début
    }, headers=auth_headers)
    assert r.status_code == 400
    assert "après l'heure de début" in r.json()["detail"]


def test_create_slot_malformed_time(client: TestClient, auth_headers):
    """Un format d'heure invalide est rejeté par la validation (422), pas un 500.

    Régression trouvée par le scan OWASP ZAP : time.fromisoformat() levait
    une ValueError non gérée.
    """
    r = client.post("/admin/slots", json={
        "date": "2027-06-10",
        "start_time": "ZAP",
        "end_time": "11:00"
    }, headers=auth_headers)
    assert r.status_code == 422


# ─── LISTE ───────────────────────────────────────────────

def test_list_admin_slots(client: TestClient, auth_headers):
    """L'admin voit tous ses créneaux."""
    client.post("/admin/slots", json=SLOT_VALIDE, headers=auth_headers)
    r = client.get("/admin/slots", headers=auth_headers)
    assert r.status_code == 200
    assert len(r.json()) == 1


def test_list_public_slots_only_available(client: TestClient, auth_headers):
    """La route publique ne retourne que les créneaux disponibles et futurs."""
    client.post("/admin/slots", json=SLOT_VALIDE, headers=auth_headers)
    r = client.get("/slots")
    assert r.status_code == 200
    slots = r.json()
    assert len(slots) == 1
    assert slots[0]["is_available"] is True


def test_list_public_slots_excludes_past(client: TestClient, auth_headers):
    """Un créneau dans le passé n'apparaît pas côté client."""
    client.post("/admin/slots", json={
        "date": "2020-01-01",  # dans le passé
        "start_time": "10:00",
        "end_time": "11:00"
    }, headers=auth_headers)
    r = client.get("/slots")
    assert r.status_code == 200
    assert len(r.json()) == 0


# ─── SUPPRESSION ─────────────────────────────────────────

def test_delete_slot_success(client: TestClient, auth_headers):
    """L'admin peut supprimer un créneau."""
    create = client.post("/admin/slots", json=SLOT_VALIDE, headers=auth_headers)
    slot_id = create.json()["id"]

    r = client.delete(f"/admin/slots/{slot_id}", headers=auth_headers)
    assert r.status_code == 200

    slots = client.get("/admin/slots", headers=auth_headers).json()
    assert len(slots) == 0


def test_delete_slot_not_found(client: TestClient, auth_headers):
    """Supprimer un créneau inexistant retourne 404."""
    r = client.delete("/admin/slots/9999", headers=auth_headers)
    assert r.status_code == 404


def test_delete_slot_requires_auth(client: TestClient, auth_headers):
    """Supprimer un créneau sans token retourne 401."""
    create = client.post("/admin/slots", json=SLOT_VALIDE, headers=auth_headers)
    slot_id = create.json()["id"]

    r = client.delete(f"/admin/slots/{slot_id}")
    assert r.status_code == 401