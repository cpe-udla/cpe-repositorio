#!/usr/bin/env python3
"""Genera 4 slides de historia de Instagram (1080x1920, JPEG) con las
novedades de las últimas 3 horas del Observatorio del río Mapocho.

Fondo: una ilustración generada con Gemini ("Nano Banana") si existe la
variable GEMINI_API_KEY; si no, o si la API falla, un fondo gráfico propio.
El modelo solo produce el fondo (sin texto): titulares, fuentes, horas y
cifras los escribe este script, para que sean exactos. Cada slide con fondo
IA lleva la marca «Ilustración generada con IA».

Variables opcionales:
  GEMINI_API_KEY      clave de Google AI Studio
  GEMINI_IMAGE_MODEL  modelo de imagen (por defecto gemini-2.5-flash-image)

Cada set se guarda en docs/observatorio-mapocho/historias/<id>/ y se indexa
en data/historias.json. Se conservan los últimos 40 sets.
"""
import base64, io, json, math, os, random, shutil, sys, urllib.request
from zoneinfo import ZoneInfo
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFilter, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
OBS = os.path.join(RAIZ, "docs", "observatorio-mapocho")
DATA = os.path.join(OBS, "data")
DIR_H = os.path.join(OBS, "historias")
CL = ZoneInfo("America/Santiago")
W, H = 1080, 1920
M = 84                    # margen lateral
TOP, BOTTOM = 220, 1660   # zona segura (deja libre la interfaz de Instagram)
URL_OBS = "cpe-udla.org/observatorio-mapocho"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
PRIORIDAD = {"Comunicado oficial": 0, "Informe / reporte": 1, "Dato": 2, "Académico": 3, "Noticia": 4}
CONSERVAR = 40
PLURAL = {"Comunicado oficial": "comunicados oficiales", "Informe / reporte": "informes o reportes",
          "Dato": "datos", "Académico": "académicos", "Noticia": "noticias"}

BLANCO = (255, 255, 255)
ACIDO = (212, 242, 92)       # verde ácido: el «Mapocho verde»
COBRE = (214, 132, 72)
TINTA = (8, 22, 26)

ESTILO = ("Estilo: ilustración editorial gráfica tipo afiche serigráfico, formas planas y grano visible, "
          "alto contraste, paleta de azul petróleo profundo, cobre y verde ácido fluorescente. "
          "Composición vertical 9:16 con zonas oscuras amplias arriba y abajo para poner texto. "
          "Sin texto, sin letras, sin números, sin logotipos, sin banderas, sin personas reconocibles. "
          "No fotorrealista: debe leerse claramente como ilustración.")
ESCENAS = {
    "extractivismo": "Un estero andino que baja desde una cordillera nevada hacia un valle; en las laderas, "
                     "terrazas geométricas de una mina de cobre a cielo abierto y tuberías; el agua del estero "
                     "baja teñida de verde ácido y ocre por metales disueltos.",
    "politicas": "El cauce canalizado de un río que atraviesa una gran ciudad latinoamericana al atardecer, "
                 "con riberas de hormigón, puentes y una silueta de edificios con la cordillera detrás; "
                 "el agua del río brilla de un verde ácido antinatural.",
    "vulnerabilidad": "Un río que sale de la ciudad y cruza barrios de casas bajas y campos de cultivo con "
                      "canales de riego; el agua verde ácido se reparte por los canales hacia las huertas; "
                      "vista aérea suave, hora dorada.",
}


# ---------------------------------------------------------------- utilidades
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


def lineas_de(d, texto, f, ancho, max_lineas=None):
    lineas = envolver(d, texto, f, ancho)
    if max_lineas and len(lineas) > max_lineas:
        lineas = lineas[:max_lineas]
        lineas[-1] = lineas[-1].rstrip(".,;:") + "…"
    return lineas


def bloque(d, y, texto, f, color=BLANCO, x=M, ancho=W - 2 * M, interlineado=1.18, max_lineas=None):
    for ln in lineas_de(d, texto, f, ancho, max_lineas):
        d.text((x, y), ln, font=f, fill=color)
        y += int(f.size * interlineado)
    return y


def hora_cl(iso):
    t = datetime.fromisoformat(iso).astimezone(CL)
    return f"{t.day} {MESES[t.month - 1]} {t:%H:%M}"


def cubrir(im):
    """Recorta y escala a 1080x1920 sin deformar."""
    im = im.convert("RGB")
    r = max(W / im.width, H / im.height)
    im = im.resize((int(im.width * r + 0.5), int(im.height * r + 0.5)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))


# ------------------------------------------------------------------- fondos
def fondo_ia(eje):
    clave = os.environ.get("GEMINI_API_KEY", "").strip()
    if not clave:
        return None
    modelo = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image").strip()
    cuerpo = {
        "contents": [{"parts": [{"text": ESCENAS.get(eje, ESCENAS["extractivismo"]) + " " + ESTILO}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16"}},
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
        data=json.dumps(cuerpo).encode(), method="POST",
        headers={"Content-Type": "application/json", "x-goog-api-key": clave})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            resp = json.load(r)
        for parte in resp["candidates"][0]["content"]["parts"]:
            datos = (parte.get("inlineData") or parte.get("inline_data") or {}).get("data")
            if datos:
                return cubrir(Image.open(io.BytesIO(base64.b64decode(datos))))
        print("Gemini no devolvió imagen; se usa el fondo propio.", file=sys.stderr)
    except Exception as e:
        print(f"Gemini falló ({type(e).__name__}: {e}); se usa el fondo propio.", file=sys.stderr)
    return None


def fondo_propio(semilla):
    """Fondo gráfico sin IA: cauce sinuoso verde ácido sobre azul petróleo."""
    rnd = random.Random(semilla)
    im = Image.new("RGB", (W, H), TINTA)
    d = ImageDraw.Draw(im)
    for y in range(H):  # degradado vertical
        k = y / H
        d.line((0, y, W, y), fill=(int(8 + 18 * k), int(30 + 40 * k), int(38 + 30 * k)))
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dc = ImageDraw.Draw(capa)
    for (color, ancho, alfa) in ((COBRE, 260, 60), (ACIDO, 150, 120), (ACIDO, 46, 230)):
        fase = rnd.random() * 6.28
        pts = []
        for i in range(0, H + 40, 40):

            x = W * 0.5 + 300 * math.sin(i / 340 + fase) + 90 * math.sin(i / 120 + fase * 2)
            pts.append((x, i))
        dc.line(pts, fill=color + (alfa,), width=ancho, joint="curve")
    capa = capa.filter(ImageFilter.GaussianBlur(10))
    im = Image.alpha_composite(im.convert("RGBA"), capa)
    grano = Image.effect_noise((W, H), 22).convert("L")
    im = Image.blend(im.convert("RGB"), Image.merge("RGB", (grano, grano, grano)), 0.06)
    return im


def oscurecer(im, fuerza=0.55, desenfoque=0):
    if desenfoque:
        im = im.filter(ImageFilter.GaussianBlur(desenfoque))
    velo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dv = ImageDraw.Draw(velo)
    for y in range(H):  # más oscuro arriba y abajo, donde va el texto
        k = abs(y / H - 0.5) * 2
        a = int(255 * min(1, fuerza * (0.55 + 0.6 * k)))
        dv.line((0, y, W, y), fill=TINTA + (a,))
    return Image.alpha_composite(im.convert("RGBA"), velo)


# -------------------------------------------------------------------- slides
def bandas(im):
    """Franjas oscuras degradadas arriba y abajo: el texto fijo siempre se lee."""
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dc = ImageDraw.Draw(capa)
    for y in range(0, TOP + 40):
        dc.line((0, y, W, y), fill=TINTA + (int(215 * (1 - y / (TOP + 40)) ** 0.7),))
    for y in range(BOTTOM - 60, H):
        dc.line((0, y, W, y), fill=TINTA + (int(235 * min(1, (y - BOTTOM + 60) / 120)),))
    return Image.alpha_composite(im, capa)


def sombra(d, xy, texto, f, color, r=4):
    x, y = xy
    for dx, dy in ((r, r), (0, r), (r, 0)):
        d.text((x + dx, y + dy), texto, font=f, fill=TINTA)
    d.text(xy, texto, font=f, fill=color)


def marco(base, n, fecha_txt, con_ia):
    im = bandas(base.copy())
    d = ImageDraw.Draw(im)
    d.rectangle((M, TOP - 96, M + 22, TOP - 74), fill=ACIDO)
    d.text((M + 36, TOP - 104), "OBSERVATORIO RÍO MAPOCHO", font=fuente(30, True), fill=BLANCO)
    num = f"{n}/4"
    d.text((W - M - d.textlength(num, font=fuente(30, True)), TOP - 104), num, font=fuente(30, True), fill=ACIDO)
    pie = fuente(25)
    y = BOTTOM + 30
    lineas = [f"Boletín {fecha_txt} · Fuentes en {URL_OBS}",
              "Hecho con ayuda de IA para suplir labores en días festivos."]
    if con_ia:
        lineas.append("Ilustración generada con IA. No es una fotografía.")
    for ln in lineas:
        d.text((M, y), ln, font=pie, fill=(225, 232, 230))
        y += 34
    return im, d


def panel(im, caja, alfa=200):
    capa = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(capa).rounded_rectangle(caja, radius=26, fill=TINTA + (alfa,))
    return Image.alpha_composite(im, capa)


def slide_titulares(fondo, n, fecha_txt, items, titulo, con_ia):
    im, d = marco(fondo, n, fecha_txt, con_ia)
    y = TOP + 10
    d.text((M, y), titulo, font=fuente(58, True), fill=BLANCO)
    y += 100
    d.rectangle((M, y, M + 120, y + 8), fill=ACIDO)
    y += 46
    fm, ft = fuente(27, True), fuente(42, True)
    for it in items:
        meta = f"{it['tipo'].upper()} · {it['medio']} · {hora_cl(it['fecha'])}"
        lm = lineas_de(d, meta, fm, W - 2 * M - 56, 2)
        lt = lineas_de(d, it["titulo"], ft, W - 2 * M - 56, 5)
        alto = 28 + len(lm) * 33 + 12 + len(lt) * 50 + 28
        if y + alto > BOTTOM - 10:
            break
        im = panel(im, (M - 8, y, W - M + 8, y + alto))
        d = ImageDraw.Draw(im)
        d.rectangle((M - 8, y, M + 2, y + alto), fill=ACIDO if it["tipo"] != "Noticia" else COBRE)
        yy = y + 28
        for ln in lm:
            d.text((M + 28, yy), ln, font=fm, fill=ACIDO)
            yy += 33
        yy += 12
        for ln in lt:
            d.text((M + 28, yy), ln, font=ft, fill=BLANCO)
            yy += 50
        y += alto + 26
    return im


def guardar(im, ruta):
    im.convert("RGB").save(ruta, "JPEG", quality=90, optimize=True, progressive=True)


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
    resto = base[3:6] or [i for i in feed if i not in base][:3]

    cnt = {}
    for i in base:
        for e in i.get("ejes", []):
            cnt[e] = cnt.get(e, 0) + 1
    eje = max(cnt, key=cnt.get) if cnt else "extractivismo"

    t = ahora.astimezone(CL)
    fecha_txt = f"{t.day} {MESES[t.month - 1]} {t:%H:%M}"
    hid = t.strftime("%Y-%m-%dT%H%M")
    carpeta = os.path.join(DIR_H, hid)
    os.makedirs(carpeta, exist_ok=True)

    ilustracion = fondo_ia(eje)
    con_ia = ilustracion is not None
    original = ilustracion or fondo_propio(hid)
    f_portada = oscurecer(original, 0.42)
    f_texto = oscurecer(original, 0.62, desenfoque=14)

    # 1 · Portada
    im, d = marco(f_portada, 1, fecha_txt, con_ia)
    y = TOP + 40
    sombra(d, (M, y), "RÍO", fuente(84, True), ACIDO)
    y += 86
    sombra(d, (M - 6, y), "MAPOCHO", fuente(178, True), BLANCO, 6)
    y += 200
    sombra(d, (M, y), f"Boletín · {fecha_txt} h", fuente(48, True), BLANCO, 3)
    yb = BOTTOM - 420
    im = panel(im, (M - 12, yb, W - M + 12, BOTTOM - 20), 215)
    d = ImageDraw.Draw(im)
    if hay_nuevas:
        n = str(len(recientes))
        d.text((M + 20, yb + 18), n, font=fuente(190, True), fill=ACIDO)
        x = M + 40 + d.textlength(n, font=fuente(190, True))
        bloque(d, yb + 60, "novedades verificables en las últimas 3 horas", fuente(44, True), x=x, ancho=W - M - x - 10)
        conteo = {}
        for i in recientes:
            conteo[i["tipo"]] = conteo.get(i["tipo"], 0) + 1
        resumen = " · ".join(f"{c} {(PLURAL.get(k, k.lower()) if c > 1 else k.lower())}" for k, c in sorted(conteo.items(), key=lambda x: PRIORIDAD.get(x[0], 9)))
        bloque(d, yb + 250, resumen, fuente(34), x=M + 20, ancho=W - 2 * M - 40, max_lineas=3)
    else:
        bloque(d, yb + 40, "Sin novedades nuevas en las últimas 3 horas.", fuente(54, True), x=M + 20, ancho=W - 2 * M - 40)
        bloque(d, yb + 230, "Repasamos lo último confirmado por las fuentes.", fuente(38), x=M + 20, ancho=W - 2 * M - 40)
    guardar(im, os.path.join(carpeta, "slide-1.jpg"))

    # 2 y 3 · Titulares
    guardar(slide_titulares(f_texto, 2, fecha_txt, base[:3], "Lo que informan las fuentes", con_ia),
            os.path.join(carpeta, "slide-2.jpg"))
    guardar(slide_titulares(f_texto, 3, fecha_txt, resto, "Más novedades", con_ia),
            os.path.join(carpeta, "slide-3.jpg"))

    # 4 · Lectura CPE + aviso
    opciones = [p for p in papers["papers"] if p["eje"] == eje]
    paper = opciones[(t.hour // 3) % len(opciones)] if opciones else None
    im, d = marco(f_texto, 4, fecha_txt, con_ia)
    y = TOP + 10
    d.text((M, y), "Para leer la crisis", font=fuente(64, True), fill=BLANCO)
    y += 96
    d.text((M, y), papers["ejes"][eje]["nombre"].upper(), font=fuente(34, True), fill=ACIDO)
    y += 74
    if paper:
        ft, fr = fuente(50, True), fuente(34)
        lt = lineas_de(d, paper["titulo"], ft, W - 2 * M - 64, 6)
        lr = lineas_de(d, paper["revista"], fr, W - 2 * M - 64, 2)
        alto = 40 + len(lt) * 60 + 18 + len(lr) * 42 + 40
        im = panel(im, (M - 8, y, W - M + 8, y + alto), 215)
        d = ImageDraw.Draw(im)
        d.rectangle((M - 8, y, M + 4, y + alto), fill=ACIDO)
        yy = y + 40
        for ln in lt:
            d.text((M + 32, yy), ln, font=ft, fill=BLANCO)
            yy += 60
        yy += 18
        for ln in lr:
            d.text((M + 32, yy), ln, font=fr, fill=ACIDO)
            yy += 42
        y += alto + 30
    im = panel(im, (M - 8, y - 6, W - M + 8, min(BOTTOM - 70, y + 480)), 200)
    d = ImageDraw.Draw(im)
    y += 28
    if paper:
        y = bloque(d, y, "Publicación del Centro Producción del Espacio. No trata este derrame en particular; "
                         "ofrece herramientas para interpretarlo.", fuente(32), x=M + 24, ancho=W - 2 * M - 48, max_lineas=3) + 44
    y = bloque(d, y, "Todas las fuentes, enlazadas:", fuente(40), x=M + 24, max_lineas=1) + 4
    y = bloque(d, y, URL_OBS, fuente(44, True), color=ACIDO, x=M + 24, ancho=W - 2 * M - 48, max_lineas=2) + 44
    bloque(d, y, "Este reporte fue realizado con ayuda de inteligencia artificial para suplir labores durante "
                 "los días festivos. Los titulares reproducen a sus fuentes originales.", fuente(31), x=M + 24, ancho=W - 2 * M - 48, max_lineas=5)
    guardar(im, os.path.join(carpeta, "slide-4.jpg"))

    idx_ruta = os.path.join(DATA, "historias.json")
    try:
        indice = json.load(open(idx_ruta, encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        indice = {"historias": []}
    indice["historias"] = [h for h in indice["historias"] if h["id"] != hid]
    indice["historias"].insert(0, {
        "id": hid, "generado": ahora.isoformat(), "novedades": len(recientes),
        "slides": [f"historias/{hid}/slide-{n}.jpg" for n in range(1, 5)],
        "ilustracion_ia": con_ia,
        "fuentes": [{"titulo": i["titulo"], "medio": i["medio"], "url": i["url"]} for i in (base[:3] + resto)],
        "lectura": paper,
        "instagram": {"estado": "pendiente"},
    })
    for viejo in indice["historias"][CONSERVAR:]:
        shutil.rmtree(os.path.join(DIR_H, viejo["id"]), ignore_errors=True)
    indice["historias"] = indice["historias"][:CONSERVAR]
    with open(idx_ruta, "w", encoding="utf-8") as f:
        json.dump(indice, f, ensure_ascii=False, indent=1)
    print(f"Historias {hid}: {len(recientes)} novedades · fondo {'IA' if con_ia else 'propio'}")


if __name__ == "__main__":
    generar()
