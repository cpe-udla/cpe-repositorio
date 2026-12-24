#!/usr/bin/env python3
"""Observatorio del río Mapocho — actualizador horario (CPE-UDLA).

Recoge titulares de noticias, comunicados oficiales, informes y datos desde
Google News RSS, los clasifica y los asocia a lecturas del CPE por palabras
clave. Es extractivo: publica cada titular tal como lo emite su fuente, con
enlace, hora y medio. No reescribe ni resume contenidos.

Salidas (en docs/observatorio-mapocho/data/):
  archivo.json           memoria permanente de todo lo detectado (nunca se recorta)
  feed.json              vista con las 400 publicaciones más recientes del archivo
  estado.json            última consulta automática y contadores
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
    # empresa, justicia y fiscalización
    '"Los Bronces" site:angloamerican.com',
    '"Los Bronces" site:sernageomin.cl',
    'Mapocho site:tribunalambiental.cl',
    '"Los Bronces" site:ciperchile.cl',
    '"Pérez Caldera" Los Bronces',
]

# Canales RSS de los propios emisores: no dependen de Google News.
DIRECTAS = [
    ("Sernageomin", "https://www.sernageomin.cl/feed/"),
    ("Dirección General de Aguas", "https://dga.mop.gob.cl/feed/"),
    ("CIPER Chile", "https://www.ciperchile.cl/feed/"),
    ("Interferencia", "https://interferencia.cl/rss.xml"),
]

EXCLUIR = {"dipres.gob.cl", "chilepatrimonio.gob.cl", "bibliotecanacional.gob.cl"}
RELEVANTE = re.compile(r"mapocho|los bronces|estero san francisco|r[ií]o san francisco|p[eé]rez caldera|"
                       r"anglo american(?=.*(agua|r[ií]o|sma|vertimiento|derrame|contamina|mina))", re.I)
# Homónimos sin relación con el río.
RUIDO = re.compile(r"estaci[oó]n mapocho|revista mapocho|centro cultural mapocho|^archivo de ", re.I)

OFICIALES = ("gob.cl", "sma.gob.cl", "mma.gob.cl", "gobiernosantiago.cl",
             "minsal.cl", "sag.gob.cl", "mop.gob.cl", "dga.mop.gob.cl",
             "cde.cl", "senado.cl", "camara.cl", "bcn.cl", "contraloria.cl",
             "pjud.cl", "fiscaliadechile.cl", "tribunalambiental.cl", "sernageomin.cl",
             "parquemet.cl", "santiago.cl", "providencia.cl", "lascondes.cl",
             "vitacura.cl", "lobarnechea.cl", "senapred.cl")
EMPRESAS = ("angloamerican.com", "aguasandinas.cl", "codelco.com")
UNIVERSIDADES = ("uchile.cl", "uc.cl", "usach.cl", "udla.cl", "uoh.cl", "udp.cl",
                 "uai.cl", "utem.cl", "uv.cl", "ufro.cl")
# Medios de prensa alojados en dominios universitarios.
PRENSA_UNIVERSITARIA = ("radio.uchile.cl", "radio.usach.cl", "radiousach.cl", "uchile.tv")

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


def bajar(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Observatorio CPE-UDLA)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def url_consulta(consulta):
    return ("https://news.google.com/rss/search?q=" + urllib.parse.quote(consulta + " when:7d")
            + "&hl=es-419&gl=CL&ceid=CL:es-419")


def dominio(url):
    try:
        return urllib.parse.urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


def pertenece(dom, lista):
    return any(dom == d or dom.endswith("." + d) for d in lista)


def clasificar(dom):
    """Clasifica por QUIÉN publica. No dice nada sobre la calidad ni la verificación del contenido."""
    if pertenece(dom, OFICIALES):
        return "Comunicado oficial"
    if pertenece(dom, EMPRESAS):
        return "Comunicado de empresa"
    if pertenece(dom, UNIVERSIDADES) and dom not in PRENSA_UNIVERSITARIA:
        return "Universidad"
    return "Noticia"


def clave_de(titulo, dom):
    # Titular más emisor: dos medios con el mismo titular son dos registros.
    return hashlib.sha1((norm(titulo) + "|" + dom).encode()).hexdigest()[:12]


def ejes_de(titulo, ejes):
    t = norm(titulo)
    out = []
    for clave, e in ejes.items():
        if any(re.search(r"\b" + re.escape(norm(p)) + r"\b", t) for p in e["palabras"]):
            out.append(clave)
    return out


def limpiar_titulo(titulo, medio):
    titulo = re.sub(r"<[^>]*>", "", html.unescape(titulo)).strip()
    if medio and titulo.endswith(" - " + medio):
        titulo = titulo[: -len(" - " + medio)].strip()
    return titulo


def recolectar(ejes):
    items, errores = {}, []
    desde = datetime.now(timezone.utc) - timedelta(days=7)
    canales = [(q, url_consulta(q), None) for q in CONSULTAS] + [(n, u, n) for n, u in DIRECTAS]
    for nombre, url, emisor in canales:
        try:
            raiz = ET.fromstring(bajar(url).lstrip())
        except Exception as e:  # un canal caído no detiene el resto
            errores.append(f"{nombre}: {type(e).__name__}")
            continue
        for it in raiz.iter("item"):
            enlace = (it.findtext("link") or "").strip()
            if emisor:
                medio, dom = emisor, dominio(url)
            else:
                src = it.find("source")
                medio = (src.text or "").strip() if src is not None else ""
                dom = dominio(src.get("url", "")) if src is not None else ""
            titulo = limpiar_titulo(it.findtext("title") or "", medio)
            # En los canales directos también se mira la bajada: el titular puede omitir el río.
            texto = titulo + (" " + html.unescape(it.findtext("description") or "") if emisor else "")
            if (not titulo or len(titulo) > 220 or dom in EXCLUIR
                    or not RELEVANTE.search(texto) or RUIDO.search(titulo)):
                continue
            try:
                fecha = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
            except Exception:
                continue
            if fecha < desde:
                continue
            clave = clave_de(titulo, dom)
            if clave in items:
                continue
            items[clave] = {
                "id": clave,
                "titulo": titulo,
                "medio": medio,
                "dominio": dom,
                "url": enlace,
                "fecha": fecha.isoformat(),
                "tipo": clasificar(dom),
                "ejes": ejes_de(titulo, ejes),
            }
    return items, errores, len(canales)


def cargar_archivo():
    """Memoria permanente. La primera vez se reconstruye desde los reportes ya publicados."""
    guardado = leer("archivo.json", None)
    if guardado is not None:
        return {i["id"]: i for i in guardado["items"]}
    archivo = {}
    carpeta = os.path.join(DATA, "reportes")
    previos = []
    for f in sorted(os.listdir(carpeta)) if os.path.isdir(carpeta) else []:
        previos += [dict(i, visto=i.get("visto")) for i in leer("reportes/" + f, {"items": []})["items"]]
    previos += leer("feed.json", {"items": []})["items"]
    for i in previos:
        if i["dominio"] in EXCLUIR or RUIDO.search(i["titulo"]):
            continue
        k = clave_de(i["titulo"], i["dominio"])
        if k not in archivo:
            archivo[k] = dict(i, id=k, tipo=clasificar(i["dominio"]))
    return archivo


def incorporar(archivo, encontrados, ahora):
    """Añade lo que nunca se había visto. Un mismo enlace con otro titular es un cambio de versión."""
    por_enlace = {i["url"]: k for k, i in archivo.items() if i["url"]}
    nuevos = []
    for k, it in encontrados.items():
        if k in archivo:
            continue
        anterior = por_enlace.get(it["url"])
        if anterior:
            previo = archivo[anterior]
            vistos = [v["titulo"] for v in previo.get("versiones", [])]
            if it["titulo"] != previo["titulo"] and it["titulo"] not in vistos:
                previo.setdefault("versiones", []).append({"titulo": it["titulo"], "visto": ahora.isoformat()})
            continue
        it["visto"] = ahora.isoformat()
        archivo[k] = it
        por_enlace[it["url"]] = k
        nuevos.append(it)
    return nuevos


def main():
    ahora = datetime.now(timezone.utc)
    papers = leer("papers.json", {"ejes": {}, "papers": []})
    archivo = cargar_archivo()

    encontrados, errores, canales = recolectar(papers["ejes"])
    if len(errores) == canales:
        print("Todas las consultas fallaron; no se modifica nada.", errores, file=sys.stderr)
        sys.exit(1)

    inicial = not archivo
    nuevos = incorporar(archivo, encontrados, ahora)

    orden = sorted(archivo.values(), key=lambda i: i["fecha"], reverse=True)
    escribir("archivo.json", {"actualizado": ahora.isoformat(), "items": orden})
    escribir("feed.json", {"actualizado": ahora.isoformat(), "items": orden[:400]})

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

    hora = ahora - timedelta(hours=1)
    detectados = [i for i in orden if i.get("visto") and datetime.fromisoformat(i["visto"]) >= hora]
    escribir("estado.json", {
        "ultima_verificacion": ahora.isoformat(),
        "nuevos_en_esta_verificacion": len(nuevos),
        "detectados_ultima_hora": len(detectados),
        "publicados_ultima_hora": sum(datetime.fromisoformat(i["fecha"]) >= hora for i in orden),
        "total_items": len(orden),
        "consultas": canales,
        "consultas_con_error": errores,
        "cobertura": "parcial" if errores else "completa",
        "aviso": AVISO_IA,
    })
    print(f"{len(nuevos)} nuevos · {len(orden)} en el archivo · {len(errores)} de {canales} consultas con error")

    if "--historias" in sys.argv:
        import historias
        historias.generar(ahora)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(__file__))
    main()
