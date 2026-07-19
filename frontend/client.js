// client.js

const API_URL = "http://localhost:8000"

// Mémorise le créneau cliqué par le client
let selectedSlotId = null


// ─── NAVIGATION ─────────────────────────────────────
/*
  Retire la classe "active" de toutes les sections,
  puis l'ajoute uniquement sur celle demandée.
  C'est le CSS qui fait le reste : section.active { display: block }
*/
function showSection(id) {
  document.querySelectorAll("section").forEach(s => s.classList.remove("active"))
  document.getElementById(id).classList.add("active")
}


// ─── CHARGEMENT DES CRÉNEAUX ─────────────────────────
/*
  Appelle GET /slots sur l'API.
  Si ça réussit → affiche les cartes.
  Si ça échoue → affiche un message d'erreur dans #slots-list.
*/
async function loadSlots() {
  showSection("loading")

  try {
    const response = await fetch(`${API_URL}/slots`)

    if (!response.ok) {
      throw new Error("Erreur serveur")
    }

    const slots = await response.json()
    renderSlots(slots)

  } catch (error) {
    showSection("slots")
    document.getElementById("slots-list").innerHTML =
      "<p>Impossible de charger les créneaux. Réessayez plus tard.</p>"
  }
}


// ─── AFFICHAGE DES CARTES ────────────────────────────
/*
  Reçoit un tableau de créneaux depuis l'API.
  Crée une carte HTML pour chacun et l'injecte dans #slots-list.
  Si le tableau est vide, affiche un message.
*/
function renderSlots(slots) {
  const container = document.getElementById("slots-list")
  container.innerHTML = ""

  if (slots.length === 0) {
    container.innerHTML = "<p>Aucun créneau disponible pour le moment.</p>"
    showSection("slots")
    return
  }

  slots.forEach(slot => {
    // Formatte la date : "2026-06-10" → "mercredi 10 juin 2026"
    const date = new Date(slot.date + "T00:00:00")
    const dateStr = date.toLocaleDateString("fr-FR", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric"
    })

    // Formatte l'heure : "10:00:00" → "10h00"
    const start = slot.start_time.slice(0, 5).replace(":", "h")
    const end = slot.end_time.slice(0, 5).replace(":", "h")

    // Crée la carte
    const card = document.createElement("div")
    card.className = "slot-card"
    card.innerHTML = `
      <div class="slot-date">${dateStr}</div>
      <div class="slot-time">${start} — ${end}</div>
    `

    // Au clic : mémorise l'id, affiche le récap, bascule vers le formulaire
    card.addEventListener("click", () => {
      selectedSlotId = slot.id
      document.getElementById("selected-slot").textContent =
        `Créneau sélectionné : ${dateStr} de ${start} à ${end}`
      showSection("form")
    })

    container.appendChild(card)
  })

  showSection("slots")
}


// ─── SOUMISSION DU FORMULAIRE ────────────────────────
/*
  Écoute le submit du formulaire.
  e.preventDefault() empêche le rechargement de la page (comportement HTML par défaut).
  Envoie POST /reservations avec les données du client.
*/
document.getElementById("reservation-form").addEventListener("submit", async (e) => {
  e.preventDefault()

  const button = e.target.querySelector("button[type='submit']")
  button.disabled = true
  button.textContent = "Envoi en cours..."

  const body = {
    slot_id: selectedSlotId,
    first_name: document.getElementById("first-name").value.trim(),
    last_name: document.getElementById("last-name").value.trim(),
    phone: document.getElementById("phone").value.trim(),
    email: document.getElementById("email").value.trim() || null,
  }

  try {
    const response = await fetch(`${API_URL}/reservations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    })

    if (!response.ok) {
      const error = await response.json()
      throw new Error(error.detail || "Erreur lors de la réservation")
    }

    // Réservation confirmée → on bascule vers la section confirmation
    showSection("confirmation")

  } catch (error) {
    alert(error.message)
    button.disabled = false
    button.textContent = "Confirmer le rendez-vous"
  }
})


// ─── POINT D'ENTRÉE ──────────────────────────────────
// Lancé dès que le fichier est chargé par le navigateur
showSection("loading")
loadSlots()