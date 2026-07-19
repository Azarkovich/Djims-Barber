# test_env.py — à la racine du projet, à supprimer après

from dotenv import load_dotenv
import os

load_dotenv()

variables = [
    "SECRET_KEY",
    "DATABASE_URL",
    "SMTP_HOST",
    "SMTP_PORT",
    "SMTP_USER",
    "SMTP_PASSWORD",
    "ADMIN_EMAIL",
]

tous_ok = True

for var in variables:
    valeur = os.getenv(var)
    if not valeur:
        print(f"❌  {var} — manquante ou vide")
        tous_ok = False
    else:
        # On affiche jamais la vraie valeur, juste qu'elle existe
        print(f"✅  {var} — présente")

if tous_ok:
    print("\nToutes les variables sont chargées.")
else:
    print("\nCorrige les variables manquantes dans ton .env")