#!/usr/bin/env python3
"""Observatorio del río Mapocho — actualizador horario (CPE-UDLA).

Recoge titulares de noticias, comunicados oficiales, informes y datos desde
Google News RSS, los clasifica y los asocia a lecturas del CPE por palabras
clave. Es extractivo: publica cada titular tal como lo emite su fuente, con
enlace, hora y medio. No reescribe ni resume contenidos.

Salidas (en docs/observatorio-mapocho/data/):
  feed.json              ítems acumulados (más recientes primero)
  estado.json            última verificación y contadores
  reportes.json          índice de reportes horarios
  reportes/<id>.json     reporte horario (solo si hubo novedades)

Uso:  python scripts/observatorio/actualizar.py [--historias]
"""
import json, os, re, sys, hashlib, html, unicodedata
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(RAIZ, "docs", "observatorio-mapocho", "data")
CL = ZoneInfo("America/Santiago")

AVISO_IA = ("Este reporte fue realizado con ayuda de inteligencia artificial "
            "para suplir labores durante los días festivos. Cada entrada "
            "reproduce el titular de su fuente original, enlazada para su "
            "verificación.")

CONSULTAS = [
    '"río Mapocho"',
    'Mapocho contaminación',
    '"Los Bronces" Anglo American Mapocho',
    '"estero San Francisco"',
    'Mapocho manganeso',
    'Mapocho alerta sanitaria',
    # fuentes oficiales y académicas
    'Mapocho site:gob.cl',
    'Mapocho site:sma.gob.cl',
    'Mapocho site:mma.gob.cl',
    'Mapocho site:gobiernosantiago.cl',
    'Mapocho site:minsal.cl',
    'Mapocho site:sag.gob.cl',
    'Mapocho site:mop.gob.cl',
    'Mapocho site:cde.cl',
    'Mapocho site:uchile.cl',
    'Mapocho site:uc.cl',
]

EXCLUIR = {"dipres.gob.cl"}
RELEVANTE = re.compile(r"mapocho|los bronces|estero san francisco", re.I)

OFICIALES = ("gob.cl", "sma.gob.cl", "mma.gob.cl", "gobiernosantiago.cl",
             "minsal.cl", "sag.gob.cl", "mop.gob.cl", "dga.mop.gob.cl",
             "cde.cl", "senado.cl", "camara.cl", "bcn.cl", "contraloria.cl",
             "pjud.cl", "fiscaliadechile.cl", "tribunalambiental.cl",
             "parquemet.cl", "santiago.cl", "providencia.cl", "lascondes.cl",
             "vitacura.cl", "lobarnechea.cl", "senapred.cl")
ACADEMICAS = ("uchile.cl", "uc.cl", "usach.cl", "udla.cl", "uoh.cl", "udp.cl",
              "uai.cl", "utem.cl", "colegiomedico.cl", "uv.cl", "ufro.cl",
              "Universidad", "Pontificia", "Colegio Médico")

RE_INFORME = re.compile(r"\b(informe|reporte|estudio|an[aá]lisis|monitoreo|muestreo|muestras|"
                        r"resultados|mediciones|medici[oó]n|laboratorio|peritaje)\b", re.I)
RE_DATO = re.compile(r"(\d+[.,]?\d*\s?(%|veces|mg|ppm|litros|l/s|m3|km|toneladas|"
                     r"hect[aá]reas|personas|familias))|\bph\b|\bácid", re.I)
RE_COMUNICADO = re.compile(r"\b(comunicado|declaraci[oó]n p[uú]blica|resoluci[oó]n|decreta|"
                           r"anuncia|informa)\b", re.I)


def norm(t):
    t = unicodedata.normalize("NFKD", t.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def leer(nombre, defecto):
    ruta = os.path.join(DATA, nombre)
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def escribir(nombre, obj):
    ruta = os.path.join(DATA, nombre)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)


def descargar(consulta):
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(consulta + " when:7d")
           + "&hl=es-419&gl=CL&ceid=CL:es-419")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Observatorio CPE-UDLA)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def dominio(url):
    try:
        return urllib.parse.urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


def clasificar(titulo, medio, dom):
    if any(dom == o or dom.endswith("." + o) for o in OFICIALES):
        return "Comunicado oficial"
    if any(dom.endswith(a) for a in ACADEMICAS if "." in a) or any(a in medio for a in ACADEMICAS if "." not in a):
        return "Académico"
    if RE_INFORME.search(titulo):
        return "Informe / reporte"
    if RE_DATO.search(titulo):
        return "Dato"
    return "Noticia"


def ejes_de(titulo, ejes):
    t = norm(titulo)
    out = []
    for clave, e in ejes.items():
        if any(re.search(r"\b" + re.escape(norm(p)) + r"\b", t) for p in e["palabras"]):
            out.append(clave)
    return out


def limpiar_titulo(titulo, medio):
    titulo = html.unescape(titulo).strip()
    if medio and titulo.endswith(" - " + medio):
        titulo = titulo[: -len(" - " + medio)].strip()
    return titulo


def recolectar(ejes):
    items, errores = {}, []
    for q in CONSULTAS:
        try:
            raiz = ET.fromstring(descargar(q))
        except Exception as e:  # una consulta caída no detiene el resto
            errores.append(f"{q}: {type(e).__name__}")
            continue
        for it in raiz.iter("item"):
            src = it.find("source")
            medio = (src.text or "").strip() if src is not None else ""
            dom = dominio(src.get("url", "")) if src is not None else ""
            titulo = limpiar_titulo(it.findtext("title") or "", medio)
            if not titulo or not RELEVANTE.search(titulo) or len(titulo) > 220 or dom in EXCLUIR:
                continue
            try:
                fecha = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
            except Exception:
                continue
            clave = hashlib.sha1(norm(titulo).encode()).hexdigest()[:12]
            if clave in items:
                continue
            items[clave] = {
                "id": clave,
                "titulo": titulo,
                "medio": medio,
                "dominio": dom,
                "url": it.findtext("link") or "",
                "fecha": fecha.isoformat(),
                "tipo": clasificar(titulo, medio, dom),
                "ejes": ejes_de(titulo, ejes),
            }
    return items, errores


def main():
    ahora = datetime.now(timezone.utc)
    papers = leer("papers.json", {"ejes": {}, "papers": []})
    feed = leer("feed.json", {"items": []})
    previos = {i["id"]: i for i in feed["items"]}

    nuevos_raw, errores = recolectar(papers["ejes"])
    if not nuevos_raw and errores and len(errores) == len(CONSULTAS):
        print("Todas las consultas fallaron; no se modifica nada.", errores, file=sys.stderr)
        sys.exit(1)

    inicial = not previos
    nuevos = []
    for k, it in nuevos_raw.items():
        if k not in previos:
            it["visto"] = ahora.isoformat()
            previos[k] = it
            nuevos.append(it)

    todos = sorted(previos.values(), key=lambda i: i["fecha"], reverse=True)[:400]
    escribir("feed.json", {"actualizado": ahora.isoformat(), "items": todos})

    indice = leer("reportes.json", {"reportes": []})
    if nuevos:
        nuevos.sort(key=lambda i: i["fecha"], reverse=True)
        rid = ahora.astimezone(CL).strftime("%Y-%m-%dT%H%M")
        conteo = {}
        for it in nuevos:
            conteo[it["tipo"]] = conteo.get(it["tipo"], 0) + 1
        ejes_cnt = {}
        for it in nuevos:
            for e in it["ejes"]:
                ejes_cnt[e] = ejes_cnt.get(e, 0) + 1
        lecturas = []
        for eje, _ in sorted(ejes_cnt.items(), key=lambda x: -x[1]):
            lecturas += [p for p in papers["papers"] if p["eje"] == eje][:2]
        reporte = {
            "id": rid,
            "generado": ahora.isoformat(),
            "total": len(nuevos),
            "inicial": inicial,
            "por_tipo": conteo,
            "por_eje": ejes_cnt,
            "items": nuevos,
            "lecturas_cpe": lecturas[:4],
            "aviso": AVISO_IA,
        }
        escribir(f"reportes/{rid}.json", reporte)
        indice["reportes"].insert(0, {"id": rid, "generado": ahora.isoformat(),
                                      "total": len(nuevos), "inicial": inicial, "por_tipo": conteo})
        indice["reportes"] = indice["reportes"][:300]
        escribir("reportes.json", indice)

    escribir("estado.json", {
        "ultima_verificacion": ahora.isoformat(),
        "nuevos_en_esta_verificacion": len(nuevos),
        "total_items": len(todos),
        "consultas": len(CONSULTAS),
        "consultas_con_error": errores,
        "aviso": AVISO_IA,
    })
    print(f"{len(nuevos)} nuevos · {len(todos)} en total · {len(errores)} consultas con error")

    if "--historias" in sys.argv:
        import historias
        historias.generar(ahora)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(__file__))
    main()
