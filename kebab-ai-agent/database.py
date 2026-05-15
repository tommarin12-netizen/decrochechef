"""
Base de donnees SQLite pour persister clients et commandes.
"""
import aiosqlite
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "data" / "kebab.db"


async def init_db():
    DB_PATH.parent.mkdir(exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS clients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telephone TEXT UNIQUE NOT NULL,
                nom TEXT,
                adresse TEXT,
                nb_commandes INTEGER DEFAULT 0,
                preferences TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                last_order_at TEXT
            );
            CREATE TABLE IF NOT EXISTS commandes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id INTEGER,
                call_sid TEXT,
                mode_service TEXT,
                heure_retrait TEXT,
                items_json TEXT NOT NULL,
                total REAL NOT NULL,
                statut TEXT DEFAULT 'en_cours',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (client_id) REFERENCES clients(id)
            );
            CREATE INDEX IF NOT EXISTS idx_clients_tel ON clients(telephone);
            CREATE INDEX IF NOT EXISTS idx_commandes_client ON commandes(client_id);
        """)
        await db.commit()


async def get_or_create_client(telephone):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM clients WHERE telephone = ?", (telephone,))
        row = await cur.fetchone()
        if row:
            return dict(row)
        await db.execute("INSERT INTO clients (telephone) VALUES (?)", (telephone,))
        await db.commit()
        cur = await db.execute("SELECT * FROM clients WHERE telephone = ?", (telephone,))
        return dict(await cur.fetchone())


async def update_client(telephone, **fields):
    if not fields:
        return
    cols = ", ".join(f"{k} = ?" for k in fields.keys())
    vals = list(fields.values()) + [telephone]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE clients SET {cols} WHERE telephone = ?", vals)
        await db.commit()


async def get_client_history(telephone, limit=5):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            """SELECT c.* FROM commandes c
               JOIN clients cl ON c.client_id = cl.id
               WHERE cl.telephone = ?
               ORDER BY c.created_at DESC LIMIT ?""",
            (telephone, limit),
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]


async def save_order(telephone, call_sid, items, total, mode_service="emporter", heure_retrait=None):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT id FROM clients WHERE telephone = ?", (telephone,))
        row = await cur.fetchone()
        client_id = row[0] if row else None
        cur = await db.execute(
            """INSERT INTO commandes
               (client_id, call_sid, mode_service, heure_retrait, items_json, total, statut)
               VALUES (?, ?, ?, ?, ?, ?, 'confirmee')""",
            (client_id, call_sid, mode_service, heure_retrait, json.dumps(items, ensure_ascii=False), total),
        )
        commande_id = cur.lastrowid
        await db.execute(
            """UPDATE clients SET nb_commandes = nb_commandes + 1, last_order_at = ? WHERE id = ?""",
            (datetime.now().isoformat(), client_id),
        )
        await db.commit()
        return commande_id


async def get_stats_today():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        today = datetime.now().strftime("%Y-%m-%d")
        cur = await db.execute(
            """SELECT COUNT(*) as nb, COALESCE(SUM(total),0) as ca,
                      COALESCE(AVG(total),0) as ticket_moyen
               FROM commandes WHERE DATE(created_at) = ? AND statut != 'annulee'""",
            (today,),
        )
        row = dict(await cur.fetchone())
        cur = await db.execute(
            """SELECT mode_service, COUNT(*) as nb FROM commandes
               WHERE DATE(created_at) = ? GROUP BY mode_service""",
            (today,),
        )
        row["par_mode"] = {r["mode_service"] or "emporter": r["nb"] for r in await cur.fetchall()}
        cur = await db.execute(
            """SELECT strftime('%H', created_at) as h, COUNT(*) as nb,
                      COALESCE(SUM(total),0) as ca
               FROM commandes WHERE DATE(created_at) = ?
               GROUP BY h ORDER BY h""",
            (today,),
        )
        row["par_heure"] = [dict(r) for r in await cur.fetchall()]
        cur = await db.execute(
            "SELECT items_json FROM commandes WHERE DATE(created_at) = ?", (today,)
        )
        counter = {}
        for r in await cur.fetchall():
            try:
                for it in json.loads(r["items_json"]):
                    nom = it.get("nom", "?")
                    q = it.get("quantite", 1) or 1
                    counter[nom] = counter.get(nom, 0) + q
            except Exception:
                pass
        top = sorted(counter.items(), key=lambda x: -x[1])[:5]
        row["top_items"] = [{"nom": n, "quantite": q} for n, q in top]
        return row


async def get_recent_orders(limit=20, include_archived=False):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        where = "" if include_archived else "WHERE c.statut != 'archivee'"
        cur = await db.execute(
            f"""SELECT c.id, c.call_sid, c.mode_service, c.heure_retrait,
                      c.items_json, c.total, c.statut, c.created_at,
                      cl.telephone, cl.nom, cl.adresse, cl.nb_commandes
               FROM commandes c
               LEFT JOIN clients cl ON c.client_id = cl.id
               {where}
               ORDER BY c.created_at DESC LIMIT ?""",
            (limit,),
        )
        rows = []
        for r in await cur.fetchall():
            d = dict(r)
            try:
                d["items"] = json.loads(d.pop("items_json"))
            except Exception:
                d["items"] = []
            rows.append(d)
        return rows


async def update_order_status(order_id, statut):
    valides = {"en_cours", "confirmee", "preparee", "archivee", "annulee"}
    if statut not in valides:
        return False
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE commandes SET statut = ? WHERE id = ?", (statut, order_id))
        await db.commit()
        return True


async def auto_archive_old_orders(hours=48):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """UPDATE commandes SET statut = 'archivee'
               WHERE statut != 'archivee'
                 AND datetime(created_at) < datetime('now', ?)""",
            (f"-{hours} hours",),
        )
        await db.commit()
        return cur.rowcount or 0


async def search_orders(telephone=None, date_from=None, date_to=None, limit=100):
    conditions = []
    params = []
    if telephone:
        conditions.append("cl.telephone LIKE ?")
        params.append(f"%{telephone}%")
    if date_from:
        conditions.append("DATE(c.created_at) >= ?")
        params.append(date_from)
    if date_to:
        conditions.append("DATE(c.created_at) <= ?")
        params.append(date_to)
    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    params.append(limit)
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(
            f"""SELECT c.id, c.call_sid, c.mode_service, c.heure_retrait,
                       c.items_json, c.total, c.statut, c.created_at,
                       cl.telephone, cl.nom, cl.adresse, cl.nb_commandes
                FROM commandes c
                LEFT JOIN clients cl ON c.client_id = cl.id
                {where}
                ORDER BY c.created_at DESC LIMIT ?""",
            params,
        )
        rows = []
        for r in await cur.fetchall():
            d = dict(r)
            try:
                d["items"] = json.loads(d.pop("items_json"))
            except Exception:
                d["items"] = []
            rows.append(d)
        return rows
