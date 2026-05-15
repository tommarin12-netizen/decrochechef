#!/usr/bin/env bash
# Déploiement Décroche Chef sur Railway en une commande
# Prérequis : git installé + railway CLI (npm install -g @railway/cli)

set -e

echo "🥙 Déploiement Décroche Chef"
echo "============================"

# Vérifs
command -v git >/dev/null 2>&1 || { echo "❌ git n'est pas installé"; exit 1; }
command -v railway >/dev/null 2>&1 || {
    echo "❌ railway CLI manquant. Installer avec :"
    echo "    npm install -g @railway/cli"
    exit 1
}

# 1. Init git si besoin
if [ ! -d .git ]; then
    echo "→ Init git..."
    git init
    git add .
    git commit -m "Décroche Chef v1"
fi

# 2. Connexion Railway
echo "→ Connexion à Railway..."
railway login

# 3. Lier ou créer le projet
if [ ! -f .railway/config.json ]; then
    echo "→ Création du projet Railway..."
    railway init
fi

# 4. Configurer les variables d'env (interactif)
echo "→ Configuration des variables d'environnement..."
read -p "ANTHROPIC_API_KEY : " ANTHROPIC_KEY
read -p "TWILIO_ACCOUNT_SID : " TWILIO_SID
read -p "TWILIO_AUTH_TOKEN  : " TWILIO_TOKEN
read -p "TWILIO_PHONE_NUMBER (ex: +33...): " TWILIO_PHONE

railway variables set "ANTHROPIC_API_KEY=$ANTHROPIC_KEY"
railway variables set "TWILIO_ACCOUNT_SID=$TWILIO_SID"
railway variables set "TWILIO_AUTH_TOKEN=$TWILIO_TOKEN"
railway variables set "TWILIO_PHONE_NUMBER=$TWILIO_PHONE"
railway variables set "CLAUDE_MODEL=claude-sonnet-4-5-20250929"

# 5. Déployer
echo "→ Déploiement en cours..."
railway up

echo ""
echo "✅ Déployé !"
echo ""
echo "➡️ Récupère l'URL publique :"
railway domain

echo ""
echo "➡️ N'oublie pas de configurer les webhooks Twilio :"
echo "   - Voice → A Call Comes In : https://<url-railway>/voice/incoming (POST)"
echo "   - Call Status Changes     : https://<url-railway>/voice/status (POST)"
