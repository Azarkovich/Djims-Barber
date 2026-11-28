# Security Policy - Mad Barber

Documentation des choix de sécurité appliqués à cette application de prise de rendez-vous.

---

## Authentification

### Hachage des mots de passe - Argon2id

Le mot de passe administrateur est haché avec **Argon2id** via la bibliothèque `argon2-cffi`.

Argon2id a été choisi face aux alternatives courantes pour trois raisons :

- **Résistance GPU** : sa consommation mémoire élevée rend les attaques par force brute sur GPU économiquement non viables, contrairement à bcrypt ou SHA-256
- **Résistance aux side-channel attacks** : la variante `id` combine les avantages d'Argon2i (résistance aux attaques par canal auxiliaire) et d'Argon2d (résistance GPU)
- **Recommandation OWASP** : Argon2id est le premier choix de l'OWASP Password Storage Cheat Sheet depuis 2020

Le sel est généré automatiquement par la bibliothèque à chaque hachage; deux hachages du même mot de passe produisent des résultats différents.

### Tokens JWT

L'authentification admin repose sur des **JSON Web Tokens** signés avec l'algorithme **HS256**.

- Durée de vie : 60 minutes
- La `SECRET_KEY` est lue exclusivement depuis les variables d'environnement. L'application refuse de démarrer si elle est absente
- Le token est vérifié à chaque requête admin via la dépendance `get_current_admin()`
- Les tokens expirés et les signatures falsifiées sont rejetés avec une réponse 401

---

## Contrôle d'accès

Toutes les routes `/admin/*` requièrent un token JWT valide. L'absence de token, un token invalide ou un token expiré retournent systématiquement une erreur **401 Unauthorized**.

Les routes publiques (`GET /slots`, `POST /reservations`) n'exposent aucune donnée sensible : seuls les créneaux disponibles et les confirmations de réservation sont retournés.

---

## Protection contre les attaques volumétriques

Le rate limiting est implémenté via **slowapi**, par adresse IP.

| Route | Limite |
|---|---|
| `POST /admin/register` | 2 requêtes / minute |
| `POST /admin/login` | 5 requêtes / minute |
| `POST /reservations` | 3 requêtes / minute |

Le dépassement retourne une réponse **429 Too Many Requests**.

La limite sur `/admin/login` protège contre les attaques par force brute sur le mot de passe administrateur. La limite sur `/reservations` empêche un acteur malveillant de bloquer l'ensemble des créneaux disponibles par spam.

---

## Headers HTTP de sécurité

Chaque réponse HTTP inclut les headers suivants, ajoutés via un middleware FastAPI :

| Header | Valeur | Rôle |
|---|---|---|
| `X-Frame-Options` | `DENY` | Interdit l'intégration dans une iframe (protection clickjacking) |
| `X-Content-Type-Options` | `nosniff` | Empêche le navigateur de deviner le type MIME |
| `Content-Security-Policy` | `default-src 'self'` | Restreint les sources de contenu autorisées |
| `Strict-Transport-Security` | `max-age=63072000` | Force HTTPS sur 2 ans en production |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Contrôle les informations de référent transmises |

---

## CORS

La politique CORS est restreinte aux origines autorisées explicitement.

En développement, seul `http://localhost:5500` est autorisé. En production, cette valeur est remplacée par l'URL du frontend déployé. Le wildcard `*` n'est jamais utilisé en production.

Seules les méthodes `GET`, `POST` et `DELETE` sont autorisées, et seuls les headers `Authorization` et `Content-Type` sont acceptés.

---

## Gestion des secrets

Aucun secret n'est présent dans le code source :

- `SECRET_KEY` (JWT), credentials SMTP et clé API Brevo sont exclusivement dans les variables d'environnement
- Le fichier `.env` est listé dans `.gitignore` et n'est jamais commité
- Un fichier `.env.example` avec des valeurs vides documente les variables requises sans exposer de données sensibles
- L'application lève une `ValueError` explicite au démarrage si `SECRET_KEY` est absente

---

## Audit log

Chaque action sensible est enregistrée dans `audit.log` avec horodatage, type d'action et adresse IP source :

```
2026-07-03 10:24:01 | LOGIN_OK | username=djimmy | ip=127.0.0.1
2026-07-03 10:24:15 | SLOT_CREATED | date=2026-08-01 10:00-11:00 | admin=djimmy | ip=127.0.0.1
2026-07-03 10:25:03 | RESERVATION_CREATED | slot_id=1 | client=Jean Dupont | ip=127.0.0.1
2026-07-03 10:31:44 | LOGIN_FAILED | username=djimmy | ip=127.0.0.1
```

Les événements loggés : `REGISTER`, `LOGIN_OK`, `LOGIN_FAILED`, `SLOT_CREATED`, `SLOT_DELETED`, `RESERVATION_CREATED`, `RESERVATION_CANCELLED`.

---

## Tests de sécurité

Les comportements de sécurité sont couverts par des tests automatisés dans `tests/test_security.py` :

- Présence et valeurs des 5 headers HTTP sur toutes les routes
- Déclenchement du rate limiting après dépassement des seuils
- Rejet des tokens expirés
- Rejet des tokens à signature falsifiée

### Analyse dynamique (DAST) - OWASP ZAP

Le workflow `.github/workflows/security.yml` lance un scan **OWASP ZAP** (API scan) à chaque push sur `master`, sur chaque pull request et chaque lundi.

Déroulement :

1. L'API est démarrée dans le runner GitHub Actions avec une vraie base PostgreSQL (container de service), comme en production
2. `SECRET_KEY` et le mot de passe admin sont générés aléatoirement à chaque run et masqués dans les logs
3. Un compte admin de scan est créé, ainsi que quelques créneaux, pour que ZAP teste la logique des routes et pas seulement des 404
4. ZAP importe la spécification `/openapi.json` générée par FastAPI et attaque chaque route, **authentifié** avec le JWT admin (les routes `/admin/*` sont donc aussi couvertes)
5. Une étape de contrôle lit le rapport JSON : une alerte **High** fait échouer le build, une alerte **Medium** apparaît en avertissement

Le rapport HTML complet est disponible dans l'artefact `zap-report` de chaque run, et un résumé est affiché sur la page du run.

Pendant le scan uniquement, le rate limiting est désactivé (`RATE_LIMIT_ENABLED=false`) : sinon ZAP ne recevrait que des réponses 429 sur les routes les plus sensibles. Le rate limiting lui-même reste vérifié par `tests/test_security.py`. La variable vaut `true` par défaut et n'est jamais définie en production.

#### Premier scan et corrections

| Constat | Source | Avant | Correction | Après |
|---|---|---|---|---|
| `POST /admin/slots` renvoie 500 sur une heure mal formée (CWE-388, CWE-550) | ZAP | `time.fromisoformat()` lève une `ValueError` non gérée | `start_time` / `end_time` typés `time` dans le schéma Pydantic | 422 avec message de validation |
| `Cross-Origin-Resource-Policy` absent (CWE-693) | ZAP | En-tête non envoyé | `Cross-Origin-Resource-Policy: same-origin` | En-tête présent sur toutes les réponses |
| `POST /admin/register` ouvert par défaut | Revue de code | Ouvert si `REGISTER_ENABLED` n'est pas défini | Valeur par défaut `false` (fail-safe) | 403 tant que la variable n'est pas explicitement à `true` |
| Noms d'admin en double acceptés | Tests pytest | 200, deux comptes avec le même nom | Vérification avant insertion + `unique=True` sur `Admin.username` | 400 « Nom d'utilisateur déjà pris » |

Les deux derniers constats ne relèvent pas du DAST : ce sont des failles de logique métier, sans comportement HTTP anormal. ZAP ne pouvait pas les voir, ce qui montre que le scan dynamique complète les tests et la revue de code sans les remplacer.

Chaque correction est couverte par un test de non-régression (`test_create_slot_malformed_time`, `test_security_header_corp`, `test_register_closed_by_default`, `test_register_duplicate`).

---

## Points d'amélioration identifiés pour une version production

- Migrer de SQLite vers PostgreSQL
- Activer HTTPS avec un certificat TLS (Let's Encrypt)
- Ajouter une migration (Alembic) pour appliquer la contrainte `unique` sur `admin.username` aux bases déjà créées
- Mettre en place une rotation des logs d'audit (`logging.handlers.RotatingFileHandler`)
- Ajouter une validation stricte du format de numéro de téléphone côté serveur