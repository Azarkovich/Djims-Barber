# Mad Barber - Système de réservation en ligne

Application web de prise de rendez-vous pour Mad Barber, un salon de coiffure indépendant.

## Fonctionnalités

- Consultation des créneaux disponibles côté client
- Réservation en ligne avec confirmation par email
- Rappel automatique J-1 par email (intégré au serveur via APScheduler)
- Interface d'administration sécurisée (gestion des créneaux et des réservations)
- Notifications SMS via Brevo (activables sur configuration)

## Stack technique

**Backend** : Python, FastAPI, SQLModel, SQLite  
**Frontend** : HTML, CSS, JavaScript (vanilla)  
**Auth** : JWT, Argon2id  
**Notifications** : SMTP Gmail / Brevo SMS  
**Scheduler** : APScheduler (rappels J-1 intégrés à l'app)

## Installation

### Prérequis

- Python 3.11+
- pip

### Mise en place

```bash
# Cloner le dépôt
git clone https://github.com/Azarkovich/djims.git
cd djims

# Créer et activer l'environnement virtuel
python -m venv .venv
source .venv/bin/activate  # Windows : .venv\Scripts\activate

# Installer les dépendances
pip install -r requirements.txt

# Configurer les variables d'environnement
cp .env.example .env
# Remplir les valeurs dans .env (voir section ci-dessous)
```

### Variables d'environnement

| Variable | Description |
|---|---|
| `SECRET_KEY` | Clé de signature JWT. Générer avec `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DATABASE_URL` | URL de la base de données (défaut : `sqlite:///./djims.db`) |
| `SMTP_HOST` | Serveur SMTP (défaut : `smtp.gmail.com`) |
| `SMTP_PORT` | Port SMTP (défaut : `587`) |
| `SMTP_USER` | Adresse Gmail expéditrice |
| `SMTP_PASSWORD` | Mot de passe d'application Gmail |
| `ADMIN_EMAIL` | Email de réception des récaps admin |
| `BREVO_API_KEY` | Clé API Brevo (optionnel, active les SMS) |
| `SMS_SENDER` | Nom expéditeur SMS (défaut : `Djims`) |

## Lancement

### API

```bash
uvicorn app.main:app --reload
```

L'API tourne sur `http://localhost:8000`.  
La documentation interactive (Swagger) est disponible sur `http://localhost:8000/docs`.

### Frontend

```bash
cd frontend
python -m http.server 5500
```

Page client : `http://localhost:5500/index.html`  
Page admin : `http://localhost:5500/admin.html`

### Première connexion

Créer le compte admin via `POST /admin/register` (Swagger ou curl), puis désactiver cette route en production.

## Tests

```bash
python -m pytest tests/ -v
```

35 tests couvrant l'authentification, la gestion des créneaux, les réservations et la sécurité.

## Rappels automatiques J-1

Les rappels sont gérés par APScheduler, intégré directement dans le serveur FastAPI. Au démarrage de l'app, un job est planifié pour s'exécuter chaque jour à 8h00 et envoyer un rappel aux clients ayant un rendez-vous le lendemain. Aucune configuration externe n'est nécessaire.

## Sécurité

Voir [SECURITY.md](./SECURITY.md) pour le détail des choix de sécurité.

## Auteur

[Azarkovich](https://github.com/Azarkovich) - [azar-security.site](https://azar-security.site)