# Dockerfile pour Décroche Chef
# Permet de déployer sur n'importe quel hébergeur compatible Docker
# (Fly.io, Render, Hetzner, VPS, etc.) en plus de Railway.

FROM python:3.12-slim

WORKDIR /app

# Dépendances système (rien de spécial)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Dépendances Python en premier (cache Docker)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Code de l'app
COPY . .

# Le dossier data doit être un volume persistant en prod
# (sinon la base SQLite est perdue à chaque redéploiement)
VOLUME ["/app/data"]

EXPOSE 8000

# Variables d'environnement à passer au runtime :
#   ANTHROPIC_API_KEY, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
