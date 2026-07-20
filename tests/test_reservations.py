# tests/test_reservations.py

# Teste le flux complet de réservation côté client et admin.

from fastapi.testclient import TestClient


SLOT_VALIDE = {
    "date": "2027-06-10",
    "start_time": "10:00",
    "end_time": "11:00"
}

CLIENT_VALIDE = {
    "first_name": "Jean",
    "last_name": "Dupont",
    "phone": "0612345678",
    "email": "jean@example.com"
}


def creer_slot(client, auth_headers):
    """Helper : crée un créneau et retourne son id."""
    r = client.post("/admin/slots", json=SLOT_VALIDE, headers=auth_headers)
    return r.json()["id"]


# ─── CRÉATION ────────────────────────────────────────────

def test_reservation_success(client: TestClient, auth_headers):
    """Un client peut réserver un créneau disponible."""
    slot_id = creer_slot(client, auth_headers)

    r = client.post("/reservations", json={**CLIENT_VALIDE, "slot_id": slot_id})
    assert r.status_code == 201
    assert "reservation_id" in r.json()


def test_reservation_marks_slot_unavailable(client: TestClient, auth_headers):
    """Après réservation, le créneau disparaît de la vue publique."""
    slot_id = creer_slot(client, auth_headers)
    client.post("/reservations", json={**CLIENT_VALIDE, "slot_id": slot_id})

    slots = client.get("/slots").json()
    assert len(slots) == 0


def test_double_reservation_rejected(client: TestClient, auth_headers):
    """Deux clients ne peuvent pas réserver le même créneau — le second reçoit 409."""
    slot_id = creer_slot(client, auth_headers)

    client.post("/reservations", json={**CLIENT_VALIDE, "slot_id": slot_id})

    r = client.post("/reservations", json={
        "slot_id": slot_id,
        "first_name": "Paul",
        "last_name": "Martin",
        "phone": "0698765432"
    })
    assert r.status_code == 409
    assert "déjà pris" in r.json()["detail"]


def test_reservation_unknown_slot(client: TestClient):
    """Réserver un créneau inexistant retourne 404."""
    r = client.post("/reservations", json={**CLIENT_VALIDE, "slot_id": 9999})
    assert r.status_code == 404


# ─── VUE ADMIN ───────────────────────────────────────────

def test_admin_sees_reservation(client: TestClient, auth_headers):
    """L'admin voit la réservation après qu'elle a été créée."""
    slot_id = creer_slot(client, auth_headers)
    client.post("/reservations", json={**CLIENT_VALIDE, "slot_id": slot_id})

    r = client.get("/admin/reservations", headers=auth_headers)
    assert r.status_code == 200
    reservations = r.json()
    assert len(reservations) == 1
    assert reservations[0]["first_name"] == "Jean"
    assert reservations[0]["phone"] == "0612345678"


# ─── ANNULATION ──────────────────────────────────────────

def test_cancel_reservation_restores_slot(client: TestClient, auth_headers):
    """Annuler une réservation remet le créneau disponible."""
    slot_id = creer_slot(client, auth_headers)
    client.post("/reservations", json={**CLIENT_VALIDE, "slot_id": slot_id})

    reservations = client.get("/admin/reservations", headers=auth_headers).json()
    reservation_id = reservations[0]["id"]

    r = client.delete(f"/admin/reservations/{reservation_id}", headers=auth_headers)
    assert r.status_code == 200

    # Le créneau doit être à nouveau visible publiquement
    slots = client.get("/slots").json()
    assert len(slots) == 1
    assert slots[0]["is_available"] is True


def test_cancel_reservation_not_found(client: TestClient, auth_headers):
    """Annuler une réservation inexistante retourne 404."""
    r = client.delete("/admin/reservations/9999", headers=auth_headers)
    assert r.status_code == 404


def test_cancel_reservation_requires_auth(client: TestClient, auth_headers):
    """Annuler une réservation sans token retourne 401."""
    slot_id = creer_slot(client, auth_headers)
    client.post("/reservations", json={**CLIENT_VALIDE, "slot_id": slot_id})

    reservations = client.get("/admin/reservations", headers=auth_headers).json()
    reservation_id = reservations[0]["id"]

    r = client.delete(f"/admin/reservations/{reservation_id}")
    assert r.status_code == 401