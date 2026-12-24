#!/usr/bin/env python3
"""Publica en Instagram, como historias, las 4 slides del último boletín del
Observatorio del río Mapocho, mediante la API oficial de Instagram
(Content Publishing API, media_type=STORIES).

Requisitos: cuenta profesional (empresa o creador) y estos secretos:
  IG_TOKEN     token de acceso de larga duración (dura 60 días)
  IG_USER_ID   ID de la cuenta de Instagram profesional
Opcionales:
  IG_API_HOST  graph.facebook.com (inicio de sesión con Facebook, por defecto)
               o graph.instagram.com (inicio de sesión con Instagram)
  IG_API_VER   versión de la API (por defecto v21.0)
  URL_BASE     URL pública del observatorio
               (por defecto https://cpe-udla.org/observatorio-mapocho/)

Garantías:
  - No publica dos veces el mismo boletín (estado en data/historias.json).
  - Revisa el cupo diario de publicaciones y no publica si no quedan 4.
  - Espera a que las imágenes estén en línea en GitHub Pages antes de publicar.
Sale con código 0 si no hay nada que hacer o faltan los secretos.
"""
import json, os, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
IDX = os.path.join(RAIZ, "docs", "observatorio-mapocho", "data", "historias.json")

TOKEN = os.environ.get("IG_TOKEN", "").strip()
USER = os.environ.get("IG_USER_ID", "").strip()
HOST = os.environ.get("IG_API_HOST", "").strip() or "graph.facebook.com"
VER = os.environ.get("IG_API_VER", "").strip() or "v21.0"
BASE = (os.environ.get("URL_BASE", "").strip() or "https://cpe-udla.org/observatorio-mapocho/").rstrip("/") + "/"
API = f"https://{HOST}/{VER}"


def llamar(metodo, ruta, **params):
    params["access_token"] = TOKEN
    datos = urllib.parse.urlencode(params).encode()
    if metodo == "GET":
        req = urllib.request.Request(f"{API}/{ruta}?{datos.decode()}")
    else:
        req = urllib.request.Request(f"{API}/{ruta}", data=datos, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        cuerpo = e.read().decode(errors="replace")
        raise RuntimeError(f"{metodo} {ruta}: HTTP {e.code} {cuerpo[:400]}") from None


def en_linea(url, espera_max=900):
    """Espera a que GitHub Pages sirva la imagen (tras el push tarda 1–3 min)."""
    limite = time.time() + espera_max
    while time.time() < limite:
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "observatorio-cpe"})
            with urllib.request.urlopen(req, timeout=20) as r:
                if r.status == 200 and "image" in r.headers.get("Content-Type", ""):
                    return True
        except Exception:
            pass
        time.sleep(20)
    return False


def guardar(indice):
    with open(IDX, "w", encoding="utf-8") as f:
        json.dump(indice, f, ensure_ascii=False, indent=1)


def main():
    if not (TOKEN and USER):
        print("Sin IG_TOKEN / IG_USER_ID: no se publica en Instagram.")
        return 0
    try:
        indice = json.load(open(IDX, encoding="utf-8"))
    except FileNotFoundError:
        print("No hay historias todavía.")
        return 0
    if not indice["historias"]:
        return 0
    h = indice["historias"][0]
    estado = h.get("instagram", {}).get("estado")
    if estado == "publicado":
        print(f"El boletín {h['id']} ya estaba publicado.")
        return 0

    # Cupo diario
    try:
        cupo = llamar("GET", f"{USER}/content_publishing_limit", fields="config,quota_usage")
        dato = (cupo.get("data") or [{}])[0]
        total = dato.get("config", {}).get("quota_total")
        usado = dato.get("quota_usage", 0)
        if total is not None and total - usado < len(h["slides"]):
            h["instagram"] = {"estado": "omitido", "motivo": f"cupo diario insuficiente ({usado}/{total})",
                              "fecha": datetime.now(timezone.utc).isoformat()}
            guardar(indice)
            print(h["instagram"]["motivo"])
            return 0
    except RuntimeError as e:
        print(f"No se pudo leer el cupo ({e}); se intenta publicar igual.", file=sys.stderr)

    urls = [BASE + s for s in h["slides"]]
    for u in urls:
        if not en_linea(u):
            h["instagram"] = {"estado": "error", "motivo": f"imagen no disponible en línea: {u}",
                              "fecha": datetime.now(timezone.utc).isoformat()}
            guardar(indice)
            print(h["instagram"]["motivo"], file=sys.stderr)
            return 1

    publicados = list(h.get("instagram", {}).get("ids", []))
    try:
        for n, u in enumerate(urls[len(publicados):], start=len(publicados) + 1):
            cont = llamar("POST", f"{USER}/media", media_type="STORIES", image_url=u)["id"]
            for _ in range(30):  # esperar a que Instagram procese la imagen
                st = llamar("GET", cont, fields="status_code").get("status_code")
                if st == "FINISHED":
                    break
                if st in ("ERROR", "EXPIRED"):
                    raise RuntimeError(f"contenedor {cont} en estado {st}")
                time.sleep(5)
            pub = llamar("POST", f"{USER}/media_publish", creation_id=cont)["id"]
            publicados.append(pub)
            print(f"Slide {n}/4 publicada ({pub})")
            time.sleep(3)
        h["instagram"] = {"estado": "publicado", "ids": publicados,
                          "fecha": datetime.now(timezone.utc).isoformat()}
        guardar(indice)
        return 0
    except RuntimeError as e:
        h["instagram"] = {"estado": "error", "motivo": str(e)[:500], "ids": publicados,
                          "fecha": datetime.now(timezone.utc).isoformat()}
        guardar(indice)
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
