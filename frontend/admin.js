// admin.js

const API_URL = "https://mad-barber.onrender.com"

let token = null


function showSection(id) {
  document.querySelectorAll("section").forEach(s => s.classList.remove("active"))
  document.getElementById(id).classList.add("active")
}


function formatDate(dateStr) {
  const d = new Date(dateStr + "T00:00:00")
  return d.toLocaleDateString("fr-FR", {
    weekday: "short", day: "numeric", month: "long", year: "numeric"
  })
}

function formatTime(timeStr) {
  return timeStr.slice(0, 5).replace(":", "h")
}

async function authFetch(path, options = {}) {
  return fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "Authorization": `Bearer ${token}`,
      ...options.headers,
    }
  })
}


// Login
document.getElementById("login-form").addEventListener("submit", async (e) => {
  e.preventDefault()

  const username = document.getElementById("username").value.trim()
  const password = document.getElementById("password").value.trim()
  const errorEl = document.getElementById("login-error")
  errorEl.textContent = ""

  try {
    const response = await fetch(`${API_URL}/admin/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: `username=${encodeURIComponent(username)}&password=${encodeURIComponent(password)}`
    })

    if (!response.ok) throw new Error("Identifiants incorrects")

    const data = await response.json()
    token = data.access_token

    await loadDashboard()
    showSection("dashboard")

  } catch (error) {
    errorEl.textContent = error.message
  }
})


// Déconnexion
document.getElementById("logout-btn").addEventListener("click", () => {
  token = null
  document.getElementById("login-form").reset()
  showSection("login")
})


async function loadDashboard() {
  await Promise.all([loadReservations(), loadSlots()])
}


// Réservations
async function loadReservations() {
  const container = document.getElementById("reservations-list")
  container.innerHTML = "<p>Chargement...</p>"

  try {
    const [resResponse, slotsResponse] = await Promise.all([
      authFetch("/admin/reservations"),
      authFetch("/admin/slots")
    ])

    const reservations = await resResponse.json()
    const slots = await slotsResponse.json()

    if (reservations.length === 0) {
      container.innerHTML = "<p class='empty'>Aucune réservation pour le moment.</p>"
      return
    }

    container.innerHTML = ""

    for (const r of reservations) {
      const slot = slots.find(s => s.id === r.slot_id)

      const card = document.createElement("div")
      card.className = "admin-card"
      card.innerHTML = `
        <div class="card-info">
          <span class="card-name">${r.first_name} ${r.last_name}</span>
          <span class="card-phone">${r.phone}</span>
          ${slot ? `<span class="card-date">${formatDate(slot.date)} — ${formatTime(slot.start_time)}</span>` : ""}
        </div>
        <button class="btn-danger" data-id="${r.id}">Annuler</button>
      `

      card.querySelector(".btn-danger").addEventListener("click", () => cancelReservation(r.id))
      container.appendChild(card)
    }

  } catch (error) {
    container.innerHTML = "<p class='error'>Erreur lors du chargement.</p>"
  }
}


async function cancelReservation(id) {
  if (!confirm("Annuler cette réservation ?")) return

  try {
    const response = await authFetch(`/admin/reservations/${id}`, { method: "DELETE" })
    if (!response.ok) throw new Error()
    await loadDashboard()
  } catch {
    alert("Erreur lors de l'annulation.")
  }
}


// Créneaux
async function loadSlots() {
  const container = document.getElementById("slots-list")
  container.innerHTML = "<p>Chargement...</p>"

  try {
    const response = await authFetch("/admin/slots")
    const slots = await response.json()

    if (slots.length === 0) {
      container.innerHTML = "<p class='empty'>Aucun créneau créé.</p>"
      return
    }

    container.innerHTML = ""

    slots.forEach(slot => {
      const card = document.createElement("div")
      card.className = `admin-card ${slot.is_available ? "" : "card-booked"}`
      card.innerHTML = `
        <div class="card-info">
          <span class="card-date">${formatDate(slot.date)}</span>
          <span class="card-time">${formatTime(slot.start_time)} — ${formatTime(slot.end_time)}</span>
          <span class="card-status">${slot.is_available ? "Disponible" : "Réservé"}</span>
        </div>
        ${slot.is_available
          ? `<button class="btn-danger" data-id="${slot.id}">Supprimer</button>`
          : ""}
      `

      if (slot.is_available) {
        card.querySelector(".btn-danger").addEventListener("click", () => deleteSlot(slot.id))
      }

      container.appendChild(card)
    })

  } catch (error) {
    container.innerHTML = "<p class='error'>Erreur lors du chargement.</p>"
  }
}


async function deleteSlot(id) {
  if (!confirm("Supprimer ce créneau ?")) return

  try {
    const response = await authFetch(`/admin/slots/${id}`, { method: "DELETE" })
    if (!response.ok) throw new Error()
    await loadDashboard()
  } catch {
    alert("Erreur lors de la suppression.")
  }
}


// Créer un créneau
document.getElementById("slot-form").addEventListener("submit", async (e) => {
  e.preventDefault()

  const errorEl = document.getElementById("slot-error")
  errorEl.textContent = ""

  const body = {
    date: document.getElementById("slot-date").value,
    start_time: document.getElementById("slot-start").value,
    end_time: document.getElementById("slot-end").value,
  }

  try {
    const response = await authFetch("/admin/slots", {
      method: "POST",
      body: JSON.stringify(body)
    })

    if (!response.ok) {
      const error = await response.json()
      throw new Error(error.detail || "Erreur lors de la création")
    }

    e.target.reset()
    await loadDashboard()

  } catch (error) {
    errorEl.textContent = error.message
  }
})


showSection("login")