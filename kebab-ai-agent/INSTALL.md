# Installation rapide chez un client

## TL;DR (5 minutes en mode expert)

```bash
# 1. Configurer le client
python scripts/new_client.py

# 2. Déployer sur Railway
bash scripts/deploy.sh

# 3. Lier les webhooks Twilio (voir manuel PDF)
```

## Détaillé : voir `Decroche_Chef_Manuel_Installation.pdf`

Le manuel PDF couvre :
- Création du compte Twilio
- Déploiement Railway
- Configuration des webhooks
- Installation chez le client (écran, imprimante)
- Modèle économique et tarification
- Checklist le jour J
- Dépannage courant

## Fichiers du déploiement

- `Procfile`, `railway.json` → config Railway
- `Dockerfile`, `.dockerignore` → déploiement Docker (alternative)
- `runtime.txt` → version Python
- `.gitignore` → ne pas commiter .env et la base
- `scripts/new_client.py` → onboarding interactif
- `scripts/deploy.sh` → déploiement Railway en une commande

## Variables d'environnement à définir en prod

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` | Clé Claude (sk-ant-...) |
| `TWILIO_ACCOUNT_SID` | ACxxxxx |
| `TWILIO_AUTH_TOKEN` | Token Twilio |
| `TWILIO_PHONE_NUMBER` | +33xxxxxxxxx |
| `CLAUDE_MODEL` | claude-sonnet-4-5-20250929 |
| `AUTO_ARCHIVE_HOURS` | 48 (par défaut) |
| `PORT` | Auto sur Railway |

## ⚠️ Volume persistant pour la base

Sur Railway, configurer un **volume** sur `/app/data` pour ne pas perdre la base SQLite à chaque redéploiement.

Sur Docker / Fly.io, monter un volume sur `/app/data`.
