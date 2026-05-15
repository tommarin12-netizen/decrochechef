"""Script de diagnostic pour la clé API Anthropic."""
import os
from pathlib import Path
from dotenv import load_dotenv

print("=" * 60)
print("DIAGNOSTIC DE LA CLÉ API ANTHROPIC")
print("=" * 60)

# 1. Le fichier .env existe-t-il ?
env_path = Path(__file__).parent / ".env"
print(f"\n1. Fichier .env recherché : {env_path}")
print(f"   Existe : {env_path.exists()}")

if env_path.exists():
    print(f"   Taille : {env_path.stat().st_size} octets")
    print(f"\n   Contenu brut du fichier .env :")
    print("   " + "-" * 50)
    with open(env_path, "rb") as f:
        raw = f.read()
    # Affiche en hex pour voir les caractères invisibles
    for i, line in enumerate(raw.decode("utf-8", errors="replace").splitlines()):
        if "API_KEY" in line or "anthropic" in line.lower():
            # masque la clé mais montre début et fin
            if "=" in line:
                k, v = line.split("=", 1)
                v_masked = v[:15] + "..." + v[-5:] if len(v) > 25 else v
                print(f"   {k}={v_masked}   (longueur valeur : {len(v)})")
            else:
                print(f"   {line[:30]}")

# 2. Charger via dotenv
print(f"\n2. Chargement via python-dotenv :")
loaded = load_dotenv(env_path)
print(f"   load_dotenv() a réussi : {loaded}")

key = os.getenv("ANTHROPIC_API_KEY")
print(f"\n3. Clé lue depuis os.getenv :")
if key:
    print(f"   Longueur : {len(key)} caractères")
    print(f"   Début : {key[:15]}")
    print(f"   Fin : {key[-5:]}")
    print(f"   Commence par 'sk-ant-' : {key.startswith('sk-ant-')}")
    # Vérifie les espaces et caractères suspects
    if key != key.strip():
        print(f"   ⚠️  ATTENTION : la clé a des espaces avant/après !")
    if '"' in key or "'" in key:
        print(f"   ⚠️  ATTENTION : la clé contient des guillemets !")
    if "\n" in key or "\r" in key:
        print(f"   ⚠️  ATTENTION : la clé contient un saut de ligne !")
else:
    print(f"   ❌ AUCUNE clé trouvée — le .env n'est pas chargé correctement")

# 4. Test API direct
print(f"\n4. Test de la clé contre l'API Anthropic :")
if key:
    try:
        import urllib.request
        import json as _json
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            method="POST",
            data=_json.dumps({
                "model": "claude-sonnet-4-5-20250929",
                "max_tokens": 10,
                "messages": [{"role": "user", "content": "Hi"}]
            }).encode(),
            headers={
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            print(f"   ✅ Clé VALIDE — l'API a répondu code {r.status}")
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        print(f"   ❌ Erreur HTTP {e.code} : {body[:300]}")
    except Exception as e:
        print(f"   ❌ Erreur : {type(e).__name__} : {e}")

print("\n" + "=" * 60)
