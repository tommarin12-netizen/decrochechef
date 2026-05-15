# 🥙 Kebab AI — Agent vocal de prise de commande

Agent IA conversationnel qui prend les commandes au téléphone et les retranscrit en temps réel sur un écran (dashboard caisse / cuisine) avec les infos client.

## Architecture

```
┌────────────┐     appel        ┌─────────┐    webhook    ┌────────────┐
│  Client    │ ───────────────► │ Twilio  │ ────────────► │  FastAPI   │
│ (téléphone)│ ◄─────────────── │  Voice  │ ◄──────────── │   server   │
└────────────┘    TTS (Polly)   └─────────┘    TwiML      └─────┬──────┘
                                                                │
                                  ┌────────────────────────────┤
                                  │                            │
                              ┌───▼────┐                  ┌────▼────┐
                              │ Claude │                  │ SQLite  │
                              │   API  │                  │   DB    │
                              └────────┘                  └─────────┘
                                                                │
                                                                │ WebSocket
                                                                ▼
                                                         ┌────────────┐
                                                         │ Dashboard  │
                                                         │  (caisse)  │
                                                         └────────────┘
```

**Composants :**
- **Twilio Voice** → réception des appels, speech-to-text français, text-to-speech (voix Polly.Lea)
- **Claude (Anthropic)** → compréhension du langage, conversation naturelle, extraction structurée
- **FastAPI** → serveur central + webhooks Twilio + WebSocket dashboard
- **SQLite** → persistance clients (nom, téléphone, adresse, fidélité) et commandes
- **Dashboard HTML/WebSocket** → affichage temps réel des commandes en cours

## Installation

### 1. Cloner et installer les dépendances

```bash
cd kebab-ai-agent
python -m venv venv
source venv/bin/activate    # sur Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configuration

Copier `.env.example` vers `.env` et remplir :

```bash
cp .env.example .env
```

Variables minimales pour fonctionner :
- `ANTHROPIC_API_KEY` → clé API Anthropic ([console.anthropic.com](https://console.anthropic.com))
- `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER` → ([console.twilio.com](https://www.twilio.com/console))
- `PUBLIC_URL` → URL publique de votre serveur (pour les webhooks Twilio)

### 3. Lancement local

```bash
python main.py
# ou
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Le dashboard est accessible sur **http://localhost:8000**

### 4. Exposer pour Twilio (tests)

Twilio doit pouvoir appeler vos webhooks. En local, utilisez **ngrok** :

```bash
ngrok http 8000
```

Puis dans la console Twilio, sur votre numéro :
- **Voice & Fax** → **A Call Comes In** : `Webhook`
- URL : `https://votre-tunnel.ngrok.io/voice/incoming`
- Méthode : `HTTP POST`
- **Call Status Changes** : `https://votre-tunnel.ngrok.io/voice/status`

## Tester sans Twilio (mode démo)

Le dashboard inclut une **barre de démo** en bas de l'écran :

1. Cliquez sur **🎬 Nouvel appel démo** → un appel virtuel démarre
2. Tapez ce que dirait le client (ex: *"Bonjour je voudrais un kebab classique et un coca"*)
3. Appuyez sur **Entrée** → l'agent IA répond et la commande s'affiche en temps réel

C'est parfait pour tester sans dépenser de crédits Twilio.

## Configurer le menu

Le menu est dans `data/menu.json`. Structure :

```json
{
  "categories": [
    {
      "id": "kebabs",
      "nom": "Kebabs",
      "items": [
        {
          "id": "kebab_classique",
          "nom": "Kebab Classique",
          "description": "...",
          "prix": 7.50,
          "options": ["sauce", "supplement_viande"]
        }
      ]
    }
  ],
  "options_valeurs": {
    "sauce": ["blanche", "harissa", "samouraï", "..."]
  }
}
```

Pour ajouter / modifier un plat : éditez ce fichier puis redémarrez le serveur. L'agent IA reçoit automatiquement le menu mis à jour dans son prompt système.

## Informations client capturées

À chaque appel, l'agent récupère / met à jour automatiquement :

| Information | Source |
|---|---|
| **Numéro de téléphone** | Twilio (`From`) — détecté automatiquement |
| **Nom** | Demandé pendant l'appel |
| **Adresse** | Demandée si livraison |
| **Heure de retrait** | Demandée si emporter / sur place |
| **Historique commandes** | SQLite (`nb_commandes`, dernières commandes) |
| **Préférences** | Détectées via historique → contexte fourni à l'IA |

Un client connu (déjà appelé) est reconnu : *"Bonjour Monsieur Martin, comme la dernière fois ?"*

## Structure des fichiers

```
kebab-ai-agent/
├── main.py              # Serveur FastAPI + webhooks Twilio + WebSocket
├── agent.py             # Agent IA (Claude) + prompt système
├── database.py          # SQLite async (clients, commandes)
├── data/
│   ├── menu.json        # Menu configurable
│   └── kebab.db         # Base SQLite (créée au lancement)
├── templates/
│   └── dashboard.html   # Interface temps réel (caisse / cuisine)
├── static/              # (assets éventuels)
├── requirements.txt
├── .env.example
└── README.md
```

## Coûts indicatifs

Par appel d'environ 2 minutes :
- **Twilio Voice (entrant)** : ~0,015 € / min × 2 = **0,03 €**
- **Twilio Speech Recognition** : ~0,02 € / min × 2 = **0,04 €**
- **Twilio TTS (Polly)** : compris
- **Claude Sonnet** : ~5-8 tours × ~2k tokens = **~0,03-0,05 €**

**Total : ~0,10-0,15 € par appel** (vs. ~0,50 € pour 30s de prise de commande humaine au SMIC chargé).

## Déploiement production

Recommandations :
- Déployer sur **Railway**, **Fly.io** ou **Render** (Docker friendly)
- Utiliser **PostgreSQL** à la place de SQLite si plusieurs restaurants
- Activer **Twilio Voice Insights** pour suivre la qualité des appels
- Mettre un **fallback humain** : si l'IA ne comprend pas après 2 tentatives, transférer vers le numéro du restaurant
- Logger toutes les conversations pour amélioration continue

## Personnalisations courantes

**Changer la voix TTS** → dans `main.py`, `build_twiml()`, modifier `voice="Polly.Lea"` :
- `Polly.Mathieu` (homme, FR)
- `Polly.Celine` (femme, FR)
- `Polly.Lea` (femme, FR moderne) ← par défaut

**Changer le modèle IA** → dans `.env` : `CLAUDE_MODEL=claude-opus-4-6` (plus précis, plus cher).

**Brancher un système de caisse** → dans `main.py`, fonction `voice_process()` quand `result["termine"]`, envoyer la commande à votre API de caisse (Lightspeed, Sumup, Square, etc.).

## Licence

MIT — libre d'utilisation et de modification.
