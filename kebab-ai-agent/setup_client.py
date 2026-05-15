"""
Script d'onboarding Décroche Chef.
Pose 10 questions au restaurateur et configure tout :
  - settings.json (nom, adresse, horaires, voix, ton)
  - menu.json (squelette vide prêt à remplir)
  - .env (clés API Anthropic et Twilio)

Lancement :
    python setup_client.py

Pour reconfigurer un client existant :
    python setup_client.py --reset
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
SETTINGS = DATA / "settings.json"
MENU = DATA / "menu.json"
ENV = ROOT / ".env"

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def ask(question, default=None, secret=False):
    suffix = f" [{default}]" if default else ""
    val = input(f"  {question}{suffix} : ").strip()
    return val or (default or "")


def ask_yn(question, default_yes=True):
    suffix = " [O/n]" if default_yes else " [o/N]"
    while True:
        v = input(f"  {question}{suffix} : ").strip().lower()
        if not v:
            return default_yes
        if v in ("o", "oui", "y", "yes"):
            return True
        if v in ("n", "non", "no"):
            return False


def banner(text):
    print()
    print("=" * 60)
    print(f"  {text}")
    print("=" * 60)


def setup():
    DATA.mkdir(exist_ok=True)

    banner("🥙  DÉCROCHE CHEF — Configuration d'un nouveau client")
    print("Quelques questions pour configurer le restaurant.")
    print("Appuyez sur Entrée pour accepter la valeur par défaut.")

    # ============ 1. Restaurant ============
    banner("1. Informations du restaurant")
    nom = ask("Nom du restaurant", "Kebab du Coin")
    telephone = ask("Numéro de téléphone affiché aux clients", "+33123456789")
    adresse = ask("Adresse complète", "12 rue de la République, 75001 Paris")
    email = ask("Email (facultatif)", "")

    # ============ 2. Horaires ============
    banner("2. Horaires d'ouverture")
    print("Pour chaque jour : 'O' = ouvert / 'N' = fermé.")
    print("Si ouvert, indiquez les créneaux au format HH:MM-HH:MM (vide = pas de service).")
    horaires = {}
    for j in JOURS:
        print(f"\n  📅 {j.upper()}")
        ouvert = ask_yn(f"     ouvert le {j} ?", default_yes=(j != "dimanche"))
        if ouvert:
            midi = ask(f"     créneau midi (ex 11:30-14:30)", "11:30-14:30")
            soir_default = "18:00-23:00" if j not in ("vendredi", "samedi") else "18:00-02:00"
            soir = ask(f"     créneau soir (ex 18:00-23:00)", soir_default)
            horaires[j] = {"ouvert": True, "midi": midi, "soir": soir}
        else:
            horaires[j] = {"ouvert": False, "midi": "", "soir": ""}

    # ============ 3. Service ============
    banner("3. Paramètres de service")
    duree_prep = int(ask("Durée moyenne de préparation (minutes)", "15") or 15)
    delai_livr = int(ask("Délai de livraison moyen (minutes)", "30") or 30)
    rayon = float(ask("Rayon de livraison (km)", "5") or 5)
    min_livr = float(ask("Minimum de commande pour livrer (€)", "15") or 15)

    # ============ 4. IA ============
    banner("4. Voix et style de l'agent IA")
    print("Voix disponibles :")
    print("    1. Polly.Lea     (femme, FR moderne)  [recommandé]")
    print("    2. Polly.Celine  (femme, FR classique)")
    print("    3. Polly.Mathieu (homme, FR)")
    choix = ask("Votre choix (1/2/3)", "1")
    voix_map = {"1": "Polly.Lea", "2": "Polly.Celine", "3": "Polly.Mathieu"}
    voix = voix_map.get(choix, "Polly.Lea")

    print("\nTon de l'agent :")
    print("    1. Chaleureux et amical  [recommandé]")
    print("    2. Efficace et direct")
    print("    3. Convivial et bavard")
    print("    4. Professionnel et formel")
    choix_ton = ask("Votre choix (1/2/3/4)", "1")
    ton_map = {"1": "chaleureux", "2": "efficace", "3": "convivial", "4": "professionnel"}
    ton = ton_map.get(choix_ton, "chaleureux")

    # ============ 5. Clés API ============
    banner("5. Clés API (obligatoires pour fonctionner)")
    print("👉 Obtenir une clé Anthropic : https://console.anthropic.com")
    print("👉 Obtenir un compte Twilio  : https://www.twilio.com/console")
    print()
    config_apis = ask_yn("Configurer les clés API maintenant ?", default_yes=True)
    env_lines = []
    if config_apis:
        anth = ask("Clé ANTHROPIC_API_KEY (sk-ant-...)")
        twilio_sid = ask("TWILIO_ACCOUNT_SID (AC...)")
        twilio_token = ask("TWILIO_AUTH_TOKEN")
        twilio_phone = ask("TWILIO_PHONE_NUMBER (+33...)")
        env_lines = [
            f"ANTHROPIC_API_KEY={anth}",
            f"TWILIO_ACCOUNT_SID={twilio_sid}",
            f"TWILIO_AUTH_TOKEN={twilio_token}",
            f"TWILIO_PHONE_NUMBER={twilio_phone}",
            f"RESTAURANT_NAME={nom}",
            f"CLAUDE_MODEL=claude-sonnet-4-5-20250929",
        ]

    # ============ ÉCRITURE ============
    banner("📝 Sauvegarde de la configuration…")

    settings = {
        "restaurant": {
            "nom": nom,
            "telephone": telephone,
            "adresse": adresse,
            "email": email,
        },
        "horaires": horaires,
        "service": {
            "mode_force": "auto",
            "duree_preparation_min": duree_prep,
            "delai_livraison_min": delai_livr,
            "rayon_livraison_km": rayon,
            "minimum_livraison_euros": min_livr,
        },
        "ia": {"voix": voix, "ton": ton},
    }
    with open(SETTINGS, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
    print(f"   ✓ {SETTINGS}")

    # Squelette de menu si absent
    if not MENU.exists():
        squelette = {
            "restaurant": {"nom": nom, "devise": "EUR", "tva": 10.0},
            "categories": [],
            "options_valeurs": {
                "sauce": ["blanche", "harissa", "samouraï", "algérienne", "ketchup", "mayo", "barbecue", "sans sauce"],
                "viande": ["cordon bleu", "tenders", "viande hachée", "kebab", "merguez"],
                "cuisson": ["bleu", "saignant", "à point", "bien cuit"],
            },
        }
        with open(MENU, "w", encoding="utf-8") as f:
            json.dump(squelette, f, ensure_ascii=False, indent=2)
        print(f"   ✓ {MENU} (squelette créé — à remplir via /menu-admin)")
    else:
        print(f"   ↷ {MENU} déjà présent (conservé)")

    if env_lines:
        with open(ENV, "w", encoding="utf-8") as f:
            f.write("\n".join(env_lines) + "\n")
        print(f"   ✓ {ENV}")

    # ============ FIN ============
    banner("✅ Configuration terminée !")
    print()
    print(f"  Restaurant   : {nom}")
    print(f"  Adresse      : {adresse}")
    print(f"  Téléphone    : {telephone}")
    print(f"  Voix IA      : {voix}")
    print(f"  Ton          : {ton}")
    nb_ouverts = sum(1 for h in horaires.values() if h["ouvert"])
    print(f"  Ouvert       : {nb_ouverts} jours / semaine")
    print()
    print("👉 Prochaines étapes :")
    print("   1. python main.py")
    print("   2. Ouvrir http://localhost:8000/menu-admin pour saisir la carte")
    print("   3. Vérifier les horaires sur http://localhost:8000/settings")
    print("   4. Tester via le bouton démo")
    print("   5. Déployer sur Railway (voir Manuel d'installation PDF)")
    print()


if __name__ == "__main__":
    try:
        setup()
    except (KeyboardInterrupt, EOFError):
        print("\n\n❌ Configuration annulée.")
        sys.exit(1)
