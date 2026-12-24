#!/usr/bin/env python3
"""Genera 4 slides de historia de Instagram (1080x1920) con las novedades
de las últimas 3 horas del Observatorio del río Mapocho.

Fondo blanco, texto negro, Liberation Sans (métrica Helvetica). Cada set se
guarda en docs/observatorio-mapocho/historias/<id>/ y se indexa en
data/historias.json. Se conservan los últimos 40 sets.
"""
import json, os, shutil
from zoneinfo import ZoneInfo
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
OBS = os.path.join(RAIZ, "docs", "observatorio-mapocho")
DATA = os.path.join(OBS, "data")
DIR_H = os.path.join(OBS, "historias")
CL = ZoneInfo("America/Santiago")
W, H = 1080, 1920
M = 96                    # margen lateral
TOP, BOTTOM = 230, 1650   # zona segura (deja libre la interfaz de Instagram)
URL_OBS = "cpe-udla.org/observatorio-mapocho"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
PRIORIDAD = {"Comunicado oficial": 0, "Informe / reporte": 1, "Dato": 2, "Académico": 3, "Noticia": 4}
CONSERVAR = 40


def fuente(tam, negrita=False):
    nombre = "LiberationSans-Bold.ttf" if negrita else "LiberationSans-Regular.ttf"
    return ImageFont.truetype(os.path.join(AQUI, "fonts", nombre), tam)


def envolver(d, texto, f, ancho):
    palabras, lineas, actual = texto.split(), [], ""
    for p in palabras:
        prueba = (actual + " " + p).strip()
        if d.textlength(prueba, font=f) <= ancho:
            actual = prueba
        else:
            if actual:
                lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)
    return lineas


def bloque(d, y, texto, f, ancho=W - 2 * M, interlineado=1.22, max_lineas=None, centrado=False):
    lineas = envolver(d, texto, f, ancho)
    if max_lineas and len(lineas) > max_lineas:
        lineas = lineas[:max_lineas]
        lineas[-1] = lineas[-1].rstrip(".,;:") + "…"
    alto = int(f.size * interlineado)
    for ln in lineas:
        x = (W - d.textlength(ln, font=f)) / 2 if centrado else M
        d.text((x, y), ln, font=f, fill="black")
        y += alto
    return y


def lienzo(n, fecha_txt):
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    d.text((M, TOP - 90), "OBSERVATORIO DEL RÍO MAPOCHO", font=fuente(30, True), fill="black")
    d.text((W - M - d.textlength(f"{n}/4", font=fuente(30)), TOP - 90), f"{n}/4", font=fuente(30), fill="black")
    d.line((M, TOP - 40, W - M, TOP - 40), fill="black", width=3)
    pie = fuente(26)
    d.line((M, BOTTOM + 10, W - M, BOTTOM + 10), fill="black", width=2)
    y = BOTTOM + 34
    for ln in (f"Boletín {fecha_txt} · Fuentes en {URL_OBS}",
               "Hecho con ayuda de IA para suplir labores en días festivos."):
        d.text((M, y), ln, font=pie, fill="black")
        y += 38
    return im, d


def hora_cl(iso):
    t = datetime.fromisoformat(iso).astimezone(CL)
    return f"{t.day} {MESES[t.month - 1]} {t:%H:%M}"


def slide_titulares(n, fecha_txt, items, titulo):
    im, d = lienzo(n, fecha_txt)
    y = TOP + 30
    d.text((M, y), titulo, font=fuente(52, True), fill="black")
    y += 110
    for it in items:
        meta = f"{it['tipo'].upper()} · {it['medio']} · {hora_cl(it['fecha'])}"
        y = bloque(d, y, meta, fuente(28, True), max_lineas=2)
        y = bloque(d, y + 8, it["titulo"], fuente(44), max_lineas=5) + 70
        if y > BOTTOM - 120:
            break
    return im


def generar(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    feed = json.load(open(os.path.join(DATA, "feed.json"), encoding="utf-8"))["items"]
    papers = json.load(open(os.path.join(DATA, "papers.json"), encoding="utf-8"))
    desde = ahora - timedelta(hours=3)
    def reciente(i):
        f = datetime.fromisoformat(i["fecha"])
        v = datetime.fromisoformat(i.get("visto", i["fecha"]))
        return f >= desde or (v >= desde and f >= ahora - timedelta(hours=12))
    recientes = [i for i in feed if reciente(i)]
    hay_nuevas = bool(recientes)
    base = recientes or feed[:6]
    base = sorted(base, key=lambda i: (PRIORIDAD.get(i["tipo"], 9), -datetime.fromisoformat(i["fecha"]).timestamp()))

    t = ahora.astimezone(CL)
    fecha_txt = f"{t.day} {MESES[t.month - 1]} {t:%H:%M}"
    hid = t.strftime("%Y-%m-%dT%H%M")
    carpeta = os.path.join(DIR_H, hid)
    os.makedirs(carpeta, exist_ok=True)

    # 1 · Portada
    im, d = lienzo(1, fecha_txt)
    y = TOP + 220
    y = bloque(d, y, "Río Mapocho", fuente(110, True))
    y = bloque(d, y + 10, f"Boletín · {fecha_txt} h", fuente(56)) + 90
    if hay_nuevas:
        y = bloque(d, y, f"{len(recientes)} novedades verificables en las últimas 3 horas", fuente(52, True)) + 40
        conteo = {}
        for i in recientes:
            conteo[i["tipo"]] = conteo.get(i["tipo"], 0) + 1
        for tipo, c in sorted(conteo.items(), key=lambda x: PRIORIDAD.get(x[0], 9)):
            y = bloque(d, y, f"{c}  {tipo}", fuente(44))
    else:
        y = bloque(d, y, "Sin novedades nuevas en las últimas 3 horas. Repasamos lo último confirmado.", fuente(52, True))
    bloque(d, BOTTOM - 140, "Centro Producción del Espacio · UDLA", fuente(36, True))
    im.save(os.path.join(carpeta, "slide-1.png"), optimize=True)

    # 2 y 3 · Titulares
    slide_titulares(2, fecha_txt, base[:3], "Lo que informan las fuentes").save(os.path.join(carpeta, "slide-2.png"), optimize=True)
    resto = base[3:6] or feed[len(base):len(base) + 3]
    slide_titulares(3, fecha_txt, resto, "Más novedades").save(os.path.join(carpeta, "slide-3.png"), optimize=True)

    # 4 · Lectura CPE + aviso
    cnt = {}
    for i in base:
        for e in i.get("ejes", []):
            cnt[e] = cnt.get(e, 0) + 1
    eje = max(cnt, key=cnt.get) if cnt else "extractivismo"
    opciones = [p for p in papers["papers"] if p["eje"] == eje]
    paper = opciones[(t.hour // 3) % len(opciones)] if opciones else None
    im, d = lienzo(4, fecha_txt)
    y = TOP + 60
    y = bloque(d, y, "Para leer la crisis", fuente(60, True)) + 20
    y = bloque(d, y, f"Eje: {papers['ejes'][eje]['nombre']}", fuente(40)) + 50
    if paper:
        y = bloque(d, y, paper["titulo"], fuente(50, True), max_lineas=6) + 16
        y = bloque(d, y, paper["revista"], fuente(36), max_lineas=2) + 24
        y = bloque(d, y, "Publicación del CPE. No trata este derrame en particular; ofrece herramientas para interpretarlo.", fuente(32), max_lineas=3) + 60
    y = bloque(d, y, f"Todas las fuentes enlazadas en {URL_OBS}", fuente(40, True)) + 60
    bloque(d, y, "Este reporte fue realizado con ayuda de inteligencia artificial para suplir labores durante los días festivos. "
                 "Los titulares reproducen a sus fuentes originales.", fuente(32), max_lineas=5)
    im.save(os.path.join(carpeta, "slide-4.png"), optimize=True)

    idx_ruta = os.path.join(DATA, "historias.json")
    try:
        indice = json.load(open(idx_ruta, encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        indice = {"historias": []}
    indice["historias"] = [h for h in indice["historias"] if h["id"] != hid]
    indice["historias"].insert(0, {
        "id": hid, "generado": ahora.isoformat(), "novedades": len(recientes),
        "slides": [f"historias/{hid}/slide-{n}.png" for n in range(1, 5)],
        "fuentes": [{"titulo": i["titulo"], "medio": i["medio"], "url": i["url"]} for i in (base[:3] + resto)],
        "lectura": paper,
    })
    for viejo in indice["historias"][CONSERVAR:]:
        shutil.rmtree(os.path.join(DIR_H, viejo["id"]), ignore_errors=True)
    indice["historias"] = indice["historias"][:CONSERVAR]
    with open(idx_ruta, "w", encoding="utf-8") as f:
        json.dump(indice, f, ensure_ascii=False, indent=1)
    print(f"Historias {hid}: {len(recientes)} novedades")


if __name__ == "__main__":
    generar()
