"""
Script d'onboarding interactif pour un nouveau client.
Génère data/settings.json à partir de questions posées en français.

Usage :
    python scripts/new_client.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = ROOT / "data" / "settings.json"


def ask(question: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    val = input(f"  {question}{suffix} : ").strip()
    return val or default


def ask_yn(question: str, default: bool = True) -> bool:
    suffix = " [O/n]" if default else " [o/N]"
    val = input(f"  {question}{suffix} : ").strip().lower()
    if not val:
        return default
    return val in ("o", "oui", "y", "yes")


def ask_horaire(jour: str, defaults: dict) -> dict:
    print(f"\n📅 {jour.upper()}")
    ouvert = ask_yn("  Ouvert ce jour ?", defaults.get("ouvert", True))
    if not ouvert:
        return {"ouvert": False, "midi": "", "soir": ""}
    midi = ask("  Service midi (ex: 11:30-14:30, vide si pas de midi)", defaults.get("midi", ""))
    soir = ask("  Service soir (ex: 18:00-23:00, vide si pas de soir)", defaults.get("soir", ""))
    return {"ouvert": True, "midi": midi, "soir": soir}


def main():
    print("=" * 60)
    print("🥙 DÉCROCHE CHEF — Onboarding nouveau client")
    print("=" * 60)
    print("\nCe script va générer le fichier settings.json pour ce client.")
    print("Appuyez sur Entrée pour garder la valeur par défaut.\n")

    # Charge l'existant comme base de défauts
    existing = {}
    if SETTINGS_PATH.exists():
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            existing = json.load(f)

    rest_def = existing.get("restaurant", {})
    serv_def = existing.get("service", {})
    ia_def = existing.get("ia", {})
    hor_def = existing.get("horaires", {})

    # === Restaurant ===
    print("\n━━━ 🏪 INFORMATIONS DU RESTAURANT ━━━")
    restaurant = {
        "nom":       ask("Nom du restaurant",       rest_def.get("nom", "Kebab du Coin")),
        "telephone": ask("Téléphone (ex: +33123456789)", rest_def.get("telephone", "+33")),
        "adresse":   ask("Adresse complète",        rest_def.get("adresse", "")),
        "email":     ask("Email (facultatif)",      rest_def.get("email", "")),
    }

    # === Service ===
    print("\n━━━ 🛵 PARAMÈTRES SERVICE ━━━")
    service = {
        "mode_force":               "auto",
        "duree_preparation_min":    int(ask("Durée préparation (min)",        str(serv_def.get("duree_preparation_min", 15)))),
        "delai_livraison_min":      int(ask("Délai livraison (min)",          str(serv_def.get("delai_livraison_min", 30)))),
        "rayon_livraison_km":       float(ask("Rayon livraison (km)",         str(serv_def.get("rayon_livraison_km", 5)))),
        "minimum_livraison_euros":  float(ask("Minimum commande livraison (€)", str(serv_def.get("minimum_livraison_euros", 15)))),
    }

    # === IA ===
    print("\n━━━ 🤖 PARAMÈTRES IA ━━━")
    print("  Voix disponibles : Polly.Lea / Polly.Celine / Polly.Mathieu")
    print("  Tons disponibles : chaleureux / efficace / convivial / professionnel")
    ia = {
        "voix": ask("Voix de l'agent", ia_def.get("voix", "Polly.Lea")),
        "ton":  ask("Ton de l'agent",  ia_def.get("ton",  "chaleureux")),
    }

    # === Horaires ===
    print("\n━━━ 📅 HORAIRES D'OUVERTURE ━━━")
    print("(Format : HH:MM-HH:MM, ex: 11:30-14:30 — vide = pas de service)")
    horaires = {}
    for jour in ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]:
        horaires[jour] = ask_horaire(jour, hor_def.get(jour, {"ouvert": True, "midi": "", "soir": ""}))

    # === Confirmation ===
    settings = {
        "restaurant": restaurant,
        "horaires":   horaires,
        "service":    service,
        "ia":         ia,
    }

    print("\n" + "=" * 60)
    print("📋 RÉSUMÉ")
    print("=" * 60)
    print(json.dumps(settings, ensure_ascii=False, indent=2))
    print()

    if ask_yn("Enregistrer ces paramètres ?", True):
        SETTINGS_PATH.parent.mkdir(exist_ok=True)
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(settings, f, ensure_ascii=False, indent=2)
        print(f"\n✅ Enregistré dans {SETTINGS_PATH}")
        print("\n➡️ Prochaines étapes :")
        print("   1. Configurer le menu via http://localhost:8000/menu-admin")
        print("   2. Déployer sur Railway : voir scripts/deploy.sh ou le manuel PDF")
        print("   3. Connecter le numéro Twilio aux webhooks /voice/incoming et /voice/status")
    else:
        print("\n❌ Annulé. Aucun changement appliqué.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n\nAnnulé.")
        sys.exit(0)
