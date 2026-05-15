"""
Serveur principal : webhooks Twilio + dashboard temps réel via WebSocket.

Lancement local :
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload

Exposer publiquement (pour Twilio) :
    ngrok http 8000
"""
import os
import json
import asyncio
from pathlib import Path
from typing import Dict, List
from urllib.parse import quote

from dotenv import load_dotenv
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect, Form
from fastapi.responses import HTMLResponse, PlainTextResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from twilio.twiml.voice_response import VoiceResponse, Gather

import database as db
from agent import KebabAgent

load_dotenv()

app = FastAPI(title="Décroche Chef")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

agent = KebabAgent(restaurant_nom=os.getenv("RESTAURANT_NAME", "Kebab du Coin"))

# État en mémoire des conversations en cours, indexées par call_sid
# Chaque entrée : {"conversation": [...], "from": "+33...", "client": {...}, "etat": {...}}
SESSIONS: Dict[str, dict] = {}

# Connexions WebSocket actives (dashboard)
class ConnectionManager:
    def __init__(self):
        self.active: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, message: dict):
        dead = []
        for ws in self.active:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


@app.on_event("startup")
async def startup():
    await db.init_db()
    print(f"[startup] Base de données initialisée : {db.DB_PATH}")
    print(f"[startup] Restaurant : {agent.restaurant_nom}")
    print(f"[startup] Modèle Claude : {agent.model}")
    # Tâche de fond : archivage automatique toutes les heures
    asyncio.create_task(_auto_archive_loop())


async def _auto_archive_loop():
    """Toutes les heures, archive les commandes de plus de 48h.
    On NE SUPPRIME PAS : on garde tout en base pour litiges/historique."""
    hours = int(os.getenv("AUTO_ARCHIVE_HOURS", "48"))
    while True:
        try:
            n = await db.auto_archive_old_orders(hours=hours)
            if n > 0:
                print(f"[auto-archive] {n} commande(s) archivée(s) (>{hours}h)")
        except Exception as e:
            print(f"[auto-archive] Erreur : {e}")
        await asyncio.sleep(3600)  # 1h


# ============================================================
# DASHBOARD - vue temps réel pour le personnel
# ============================================================
@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/recap", response_class=HTMLResponse)
async def recap_page(request: Request):
    return templates.TemplateResponse("recap.html", {"request": request})


@app.get("/api/menu")
async def get_menu():
    return agent.menu


@app.put("/api/menu")
async def save_menu(payload: dict):
    """Sauvegarde le menu complet et recharge l'IA.
    Les changements sont pris en compte instantanément par l'agent vocal."""
    try:
        # Validation basique
        if "categories" not in payload:
            return JSONResponse({"ok": False, "error": "Champ 'categories' manquant"}, status_code=400)
        # Compatibilité : on garde la structure existante
        full_menu = dict(agent.menu)
        full_menu["categories"] = payload["categories"]
        if "options_valeurs" in payload:
            full_menu["options_valeurs"] = payload["options_valeurs"]
        if "restaurant" in payload:
            full_menu["restaurant"] = payload["restaurant"]
        agent.save_menu(full_menu)
        return {
            "ok": True,
            "nb_categories": len(full_menu["categories"]),
            "nb_items": sum(len(c.get("items", [])) for c in full_menu["categories"]),
        }
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@app.get("/menu-admin", response_class=HTMLResponse)
async def menu_admin_page(request: Request):
    return templates.TemplateResponse("menu_admin.html", {"request": request})


@app.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    return templates.TemplateResponse("settings.html", {"request": request})


@app.get("/api/settings")
async def api_get_settings():
    from agent import load_settings, is_restaurant_open
    settings = load_settings()
    ouvert, info = is_restaurant_open(settings)
    return {"settings": settings, "ouvert": ouvert, "info": info}


@app.put("/api/settings")
async def api_save_settings(payload: dict):
    from agent import save_settings as _save
    try:
        _save(payload)
        return {"ok": True}
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


@app.get("/api/stats")
async def api_stats():
    """Statistiques du jour."""
    return await db.get_stats_today()


@app.get("/api/orders/recent")
async def api_recent_orders(limit: int = 20, include_archived: bool = False):
    """Dernières commandes (archivées exclues par défaut)."""
    return await db.get_recent_orders(limit=limit, include_archived=include_archived)


@app.post("/api/orders/{order_id}/status")
async def api_update_order_status(order_id: int, payload: dict):
    """Met à jour le statut d'une commande (préparée, archivée, etc.)."""
    statut = payload.get("statut")
    ok = await db.update_order_status(order_id, statut)
    if ok:
        await manager.broadcast({
            "type": "order_status_changed",
            "order_id": order_id,
            "statut": statut,
        })
    return {"ok": ok, "order_id": order_id, "statut": statut}


@app.get("/api/orders/search")
async def api_search_orders(
    telephone: str = None,
    date_from: str = None,
    date_to: str = None,
    limit: int = 100,
):
    """Recherche dans l'historique complet (y compris archivées)."""
    return await db.search_orders(
        telephone=telephone, date_from=date_from, date_to=date_to, limit=limit
    )


@app.get("/archives", response_class=HTMLResponse)
async def archives_page(request: Request):
    return templates.TemplateResponse("archives.html", {"request": request})


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await manager.connect(ws)
    # Envoi de l'état actuel à la connexion
    snapshot = [
        {
            "call_sid": sid,
            "from": s.get("from"),
            "client": s.get("client"),
            "etat": s.get("etat"),
            "last_message": s.get("last_message"),
        }
        for sid, s in SESSIONS.items()
    ]
    await ws.send_json({"type": "snapshot", "sessions": snapshot})
    try:
        while True:
            await ws.receive_text()  # ping / keepalive
    except WebSocketDisconnect:
        manager.disconnect(ws)


async def broadcast_session(call_sid: str):
    """Diffuse l'état d'une session aux dashboards connectés."""
    s = SESSIONS.get(call_sid)
    if not s:
        return
    await manager.broadcast({
        "type": "update",
        "call_sid": call_sid,
        "from": s.get("from"),
        "client": s.get("client"),
        "etat": s.get("etat"),
        "last_message": s.get("last_message"),
        "transcription": s.get("last_user_speech"),
    })


# ============================================================
# WEBHOOKS TWILIO
# ============================================================
@app.post("/voice/incoming", response_class=PlainTextResponse)
async def voice_incoming(
    request: Request,
    CallSid: str = Form(...),
    From: str = Form(...),
):
    """Premier webhook : appel entrant. On accueille le client."""
    # Récupération / création client
    client = await db.get_or_create_client(From)
    history = await db.get_client_history(From, limit=3)

    contexte_client = "Nouveau client."
    if client["nb_commandes"] > 0:
        contexte_client = (
            f"Client connu : {client.get('nom') or 'sans nom'}, "
            f"{client['nb_commandes']} commande(s) précédente(s). "
            f"Dernières commandes : {json.dumps([json.loads(h['items_json']) for h in history], ensure_ascii=False)[:500]}"
        )

    SESSIONS[CallSid] = {
        "from": From,
        "client": client,
        "contexte_client": contexte_client,
        "conversation": [],
        "etat": None,
        "last_message": None,
        "last_user_speech": None,
    }

    # Premier tour : on laisse Claude saluer
    result = await agent.respond([], contexte_client)
    SESSIONS[CallSid]["etat"] = result
    SESSIONS[CallSid]["last_message"] = result.get("message_vocal", "")
    SESSIONS[CallSid]["conversation"].append({
        "role": "assistant",
        "content": json.dumps(result, ensure_ascii=False),
    })
    await broadcast_session(CallSid)

    return build_twiml(result.get("message_vocal", "Bonjour !"), result.get("termine", False))


@app.post("/voice/process", response_class=PlainTextResponse)
async def voice_process(
    request: Request,
    CallSid: str = Form(...),
    SpeechResult: str = Form(default=""),
):
    """Tours suivants : le client a parlé, on transcrit, on répond."""
    session = SESSIONS.get(CallSid)
    if not session:
        vr = VoiceResponse()
        vr.say("Désolé, votre session a expiré.", language="fr-FR")
        vr.hangup()
        return PlainTextResponse(str(vr), media_type="application/xml")

    user_text = SpeechResult.strip()
    if not user_text:
        user_text = "(silence)"

    session["last_user_speech"] = user_text
    session["conversation"].append({"role": "user", "content": user_text})

    result = await agent.respond(
        session["conversation"], session["contexte_client"]
    )
    session["etat"] = result
    session["last_message"] = result.get("message_vocal", "")
    session["conversation"].append({
        "role": "assistant",
        "content": json.dumps(result, ensure_ascii=False),
    })

    # Si la commande est terminée, on persiste
    if result.get("termine"):
        cmd = result.get("commande_en_cours", {})
        infos = result.get("infos_client", {})
        # Mise à jour client
        update_fields = {}
        if infos.get("nom"):
            update_fields["nom"] = infos["nom"]
        if infos.get("adresse"):
            update_fields["adresse"] = infos["adresse"]
        if update_fields:
            await db.update_client(session["from"], **update_fields)

        order_id = await db.save_order(
            telephone=session["from"],
            call_sid=CallSid,
            items=cmd.get("items", []),
            total=cmd.get("total", 0),
            mode_service=cmd.get("mode_service") or "emporter",
            heure_retrait=cmd.get("heure_retrait"),
        )
        # Notification globale : nouvelle commande confirmée
        await manager.broadcast({
            "type": "new_order",
            "order_id": order_id,
            "from": session["from"],
            "client_nom": infos.get("nom") or session["client"].get("nom") or "Client",
            "items": cmd.get("items", []),
            "total": cmd.get("total", 0),
            "mode_service": cmd.get("mode_service") or "emporter",
            "heure_retrait": cmd.get("heure_retrait"),
            "adresse": cmd.get("adresse_livraison") or infos.get("adresse"),
        })

    await broadcast_session(CallSid)
    return build_twiml(result.get("message_vocal", ""), result.get("termine", False))


@app.post("/voice/status", response_class=PlainTextResponse)
async def voice_status(CallSid: str = Form(...), CallStatus: str = Form(...)):
    """Webhook de fin d'appel."""
    if CallStatus in ("completed", "failed", "busy", "no-answer", "canceled"):
        if CallSid in SESSIONS:
            await manager.broadcast({"type": "end", "call_sid": CallSid})
            # On garde la session pour historique pendant 5 min
            asyncio.create_task(_cleanup_session(CallSid, delay=300))
    return PlainTextResponse("")


async def _cleanup_session(call_sid: str, delay: int = 300):
    await asyncio.sleep(delay)
    SESSIONS.pop(call_sid, None)


def build_twiml(message: str, termine: bool) -> PlainTextResponse:
    """Génère la réponse TwiML : on parle, puis on écoute (sauf si terminé)."""
    from agent import load_settings
    voix = load_settings().get("ia", {}).get("voix", "Polly.Lea")
    vr = VoiceResponse()
    vr.say(message, language="fr-FR", voice=voix)
    if termine:
        vr.say("Merci pour votre commande, à très vite !", language="fr-FR", voice=voix)
        vr.hangup()
    else:
        gather = Gather(
            input="speech",
            language="fr-FR",
            action="/voice/process",
            method="POST",
            speech_timeout="auto",
            timeout=5,
        )
        vr.append(gather)
        # Fallback si pas de speech
        vr.redirect("/voice/process", method="POST")
    return PlainTextResponse(str(vr), media_type="application/xml")


# ============================================================
# MODE DÉMO (sans Twilio) — utile pour tester en local
# ============================================================
# ============================================================
# MODE DÉMO (sans Twilio) — utile pour tester en local
# ============================================================
@app.post("/demo/start")
async def demo_start(payload: dict):
    """Simule un appel entrant en mode démo."""
    from_number = payload.get("from", "+33600000000")
    call_sid = f"DEMO_{int(asyncio.get_event_loop().time() * 1000)}"

    client = await db.get_or_create_client(from_number)
    history = await db.get_client_history(from_number, limit=3)
    contexte_client = "Nouveau client."
    if client["nb_commandes"] > 0:
        contexte_client = f"Client connu : {client.get('nom') or 'sans nom'}, {client['nb_commandes']} commande(s)."

    SESSIONS[call_sid] = {
        "from": from_number,
        "client": client,
        "contexte_client": contexte_client,
        "conversation": [],
        "etat": None,
        "last_message": None,
        "last_user_speech": None,
    }

    result = await agent.respond([], contexte_client)
    SESSIONS[call_sid]["etat"] = result
    SESSIONS[call_sid]["last_message"] = result.get("message_vocal", "")
    SESSIONS[call_sid]["conversation"].append({
        "role": "assistant",
        "content": json.dumps(result, ensure_ascii=False),
    })
    await broadcast_session(call_sid)
    return {"call_sid": call_sid, "agent": result}


@app.post("/demo/say")
async def demo_say(payload: dict):
    """Simule une phrase prononcée par le client en mode démo."""
    call_sid = payload["call_sid"]
    user_text = payload["text"]
    session = SESSIONS.get(call_sid)
    if not session:
        return JSONResponse({"error": "Session introuvable"}, status_code=404)

    session["last_user_speech"] = user_text
    session["conversation"].append({"role": "user", "content": user_text})

    result = await agent.respond(session["conversation"], session["contexte_client"])
    session["etat"] = result
    session["last_message"] = result.get("message_vocal", "")
    session["conversation"].append({
        "role": "assistant",
        "content": json.dumps(result, ensure_ascii=False),
    })


    if result.get("termine"):
        cmd = result.get("commande_en_cours", {})
        infos = result.get("infos_client", {})
        update_fields = {}
        if infos.get("nom"):
            update_fields["nom"] = infos["nom"]
        if infos.get("adresse"):
            update_fields["adresse"] = infos["adresse"]
        if update_fields:
            await db.update_client(session["from"], **update_fields)
        order_id = await db.save_order(
            telephone=session["from"],
            call_sid=call_sid,
            items=cmd.get("items", []),
            total=cmd.get("total", 0),
            mode_service=cmd.get("mode_service") or "emporter",
            heure_retrait=cmd.get("heure_retrait"),
        )
        await manager.broadcast({
            "type": "new_order",
            "order_id": order_id,
            "from": session["from"],
            "client_nom": infos.get("nom") or session["client"].get("nom") or "Client",
            "items": cmd.get("items", []),
            "total": cmd.get("total", 0),
            "mode_service": cmd.get("mode_service") or "emporter",
            "heure_retrait": cmd.get("heure_retrait"),
            "adresse": cmd.get("adresse_livraison") or infos.get("adresse"),
        })

    await broadcast_session(call_sid)
    return {"agent": result}


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
