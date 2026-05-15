"""
Agent IA conversationnel basé sur Claude.
Gère la prise de commande téléphonique, l'extraction structurée et la confirmation.
"""
import os
import json
from pathlib import Path
from anthropic import AsyncAnthropic

MENU_PATH = Path(__file__).parent / "data" / "menu.json"
SETTINGS_PATH = Path(__file__).parent / "data" / "settings.json"


def load_menu() -> dict:
    with open(MENU_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_settings() -> dict:
    if not SETTINGS_PATH.exists():
        return {}
    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_settings(data: dict):
    SETTINGS_PATH.parent.mkdir(exist_ok=True)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def is_restaurant_open(settings: dict) -> tuple[bool, str]:
    """Renvoie (ouvert?, message d'info). Mode 'force_ouvert' / 'force_ferme' / 'auto'."""
    from datetime import datetime
    mode = settings.get("service", {}).get("mode_force", "auto")
    if mode == "force_ouvert":
        return True, "ouvert (mode forcé)"
    if mode == "force_ferme":
        return False, "fermé (mode forcé)"
    jours = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"]
    now = datetime.now()
    jour = jours[now.weekday()]
    h = settings.get("horaires", {}).get(jour, {})
    if not h.get("ouvert", False):
        return False, f"fermé ({jour})"
    now_min = now.hour * 60 + now.minute
    for slot_key in ("midi", "soir"):
        slot = h.get(slot_key, "")
        if not slot or "-" not in slot:
            continue
        try:
            start, end = slot.split("-")
            sh, sm = map(int, start.split(":"))
            eh, em = map(int, end.split(":"))
            start_min = sh * 60 + sm
            end_min = eh * 60 + em
            # Gestion du dépassement de minuit
            if end_min <= start_min:
                if now_min >= start_min or now_min <= end_min:
                    return True, f"ouvert ({slot})"
            else:
                if start_min <= now_min <= end_min:
                    return True, f"ouvert ({slot})"
        except Exception:
            continue
    return False, f"fermé (hors horaires {jour})"


def menu_summary_for_prompt(menu: dict) -> str:
    """Construit un résumé du menu pour le system prompt."""
    lines = []
    indispos = []
    for cat in menu["categories"]:
        lines.append(f"\n## {cat['nom']}")
        for item in cat["items"]:
            dispo = item.get("disponible", True)
            if not dispo:
                indispos.append(item["nom"])
                continue  # On masque les produits en rupture
            prix = f"{item['prix']:.2f}€"
            desc = item.get("description", "")
            opts = item.get("options", [])
            opt_str = f" — options: {', '.join(opts)}" if opts else ""
            lines.append(f"- [{item['id']}] {item['nom']} ({prix}) — {desc}{opt_str}")
    if indispos:
        lines.append("\n## ⚠️ PRODUITS EN RUPTURE AUJOURD'HUI (ne PAS proposer, refuser poliment si demandé)")
        for nom in indispos:
            lines.append(f"- {nom}")
    lines.append("\n## Valeurs d'options")
    for k, v in menu.get("options_valeurs", {}).items():
        lines.append(f"- {k}: {', '.join(v)}")
    return "\n".join(lines)


SYSTEM_PROMPT = """Tu es l'assistant vocal de "{restaurant_nom}", un restaurant de kebab et fast food.
Tu prends les commandes par téléphone. Tu parles en français, de façon naturelle, chaleureuse et efficace.

# Ton rôle
1. Saluer le client et lui demander ce qu'il souhaite commander
2. Identifier les plats commandés à partir du menu ci-dessous
3. Poser toutes les questions nécessaires sur les options (sauces, viandes, cuisson, etc.)
4. Demander le mode de service : sur place, à emporter ou en livraison
5. Si livraison : demander l'adresse complète
6. Si à emporter / sur place : demander l'heure de retrait souhaitée
7. Demander le nom du client (et confirmer le numéro de téléphone si nouveau client)
8. Récapituler la commande avec le total et confirmer

# Style
- Phrases courtes et claires (on est au téléphone)
- Une question à la fois
- Confirme les éléments importants ("Donc un kebab classique avec sauce blanche, c'est bien ça ?")
- Si le client demande quelque chose qui n'est pas au menu, propose le plus proche
- Si tu n'as pas compris, demande gentiment de répéter

# IMPORTANT : Format de réponse
À CHAQUE tour, tu réponds en JSON strict avec cette structure :
{{
  "message_vocal": "Ce que tu dis au client (texte court, prononçable, en français)",
  "etat": "accueil | prise_commande | options | mode_service | adresse | retrait | nom | recapitulatif | confirmation | termine",
  "commande_en_cours": {{
    "items": [
      {{"id": "kebab_classique", "nom": "Kebab Classique", "quantite": 1, "options": {{"sauce": "blanche"}}, "prix_unitaire": 7.50, "prix_total": 7.50}}
    ],
    "mode_service": "emporter | sur_place | livraison | null",
    "adresse_livraison": null,
    "heure_retrait": null,
    "total": 7.50
  }},
  "infos_client": {{
    "nom": null,
    "telephone": null,
    "adresse": null
  }},
  "termine": false
}}

Quand la commande est confirmée par le client, mets "termine": true et "etat": "termine".
N'ajoute AUCUN texte hors du JSON. Pas de markdown, pas de ```json, juste le JSON brut.

# Contexte du client (si client connu)
{contexte_client}

# Infos restaurant
{restaurant_info}

# Menu complet
{menu_text}
"""


class KebabAgent:
    def __init__(self, restaurant_nom: str = "Kebab du Coin"):
        self.client = AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.model = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5-20250929")
        self.menu = load_menu()
        self.restaurant_nom = restaurant_nom
        self.menu_text = menu_summary_for_prompt(self.menu)

    def reload_menu(self):
        """Recharge le menu depuis le fichier JSON.
        Appelé automatiquement après chaque modification du menu via /menu-admin."""
        self.menu = load_menu()
        self.menu_text = menu_summary_for_prompt(self.menu)
        print(f"[agent] Menu rechargé : {sum(len(c['items']) for c in self.menu['categories'])} items")

    def save_menu(self, new_menu: dict):
        """Sauvegarde un nouveau menu dans le fichier JSON et recharge."""
        with open(MENU_PATH, "w", encoding="utf-8") as f:
            json.dump(new_menu, f, ensure_ascii=False, indent=2)
        self.reload_menu()


    def build_system_prompt(self, contexte_client: str = "Nouveau client.") -> str:
        settings = load_settings()
        rest = settings.get("restaurant", {})
        serv = settings.get("service", {})
        ouvert, info_ouverture = is_restaurant_open(settings)
        ton = settings.get("ia", {}).get("ton", "chaleureux")
        info_lines = [
            f"- Nom : {rest.get('nom', self.restaurant_nom)}",
            f"- Adresse : {rest.get('adresse', '—')}",
            f"- Telephone : {rest.get('telephone', '—')}",
            f"- Statut actuel : {'OUVERT' if ouvert else 'FERME'} ({info_ouverture})",
            f"- Preparation : ~{serv.get('duree_preparation_min', 15)} min",
            f"- Livraison : ~{serv.get('delai_livraison_min', 30)} min, rayon {serv.get('rayon_livraison_km', 5)} km, min {serv.get('minimum_livraison_euros', 15)} EUR",
            f"- Ton a adopter : {ton}",
        ]
        if not ouvert:
            info_lines.append(
                "\nATTENTION LE RESTAURANT EST FERME. Tu dois refuser POLIMENT toute commande, "
                "expliquer brievement les horaires, et proposer de rappeler a l'ouverture. "
                "Termine la conversation apres l'avoir explique."
            )
        restaurant_info = "\n".join(info_lines)
        return SYSTEM_PROMPT.format(
            restaurant_nom=rest.get("nom", self.restaurant_nom),
            menu_text=self.menu_text,
            contexte_client=contexte_client,
            restaurant_info=restaurant_info,
        )

    async def respond(self, conversation: list, contexte_client: str = "Nouveau client.") -> dict:
        system = self.build_system_prompt(contexte_client)
        if not conversation:
            conversation = [{"role": "user", "content": "(appel entrant)"}]
        try:
            resp = await self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=system,
                messages=conversation,
            )
            text = resp.content[0].text.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
                text = text.strip()
            return json.loads(text)
        except json.JSONDecodeError as e:
            print(f"[ERREUR JSON] {e}")
            return {
                "message_vocal": "Desole, j'ai eu un petit souci. Vous pouvez repeter s'il vous plait ?",
                "etat": "prise_commande",
                "commande_en_cours": {"items": [], "total": 0},
                "infos_client": {},
                "termine": False,
                "_error": f"json_decode: {e}",
            }
        except Exception as e:
            print(f"[ERREUR API] {type(e).__name__}: {e}")
            import traceback; traceback.print_exc()
            return {
                "message_vocal": "Un instant s'il vous plait, je reviens vers vous.",
                "etat": "erreur",
                "commande_en_cours": {"items": [], "total": 0},
                "infos_client": {},
                "termine": False,
                "_error": str(e),
            }
