#!/usr/bin/env python3
"""Genera 4 slides de historia de Instagram (1080x1920, JPEG) con las
novedades de las últimas 3 horas del Observatorio del río Mapocho.

Paleta azul, verde, café y amarillo; texto alineado a la derecha; encabezados
en Jost (sustituto libre de Futura) y textos en Liberation Sans (Helvetica).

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
PRIORIDAD = {"Comunicado oficial": 0, "Comunicado de empresa": 1, "Universidad": 2, "Noticia": 3}
CONSERVAR = 40
PLURAL = {"Comunicado oficial": "comunicados oficiales", "Comunicado de empresa": "comunicados de empresa",
          "Universidad": "de universidades", "Noticia": "noticias"}

# Paleta del observatorio (solo azules, verdes, cafés y amarillos)
AZUL_MEDIO = (0x6B, 0xA4, 0xB8)     # PANTONE 549 C
AZUL_RIO = (0x38, 0x7D, 0x94)       # PANTONE 15-4720 TCX River Blue
AZUL_HONDO = (0x1B, 0x36, 0x5D)     # PANTONE 7477 C
VERDE_SALVIA = (0x6E, 0x88, 0x78)   # PANTONE 5625 C
VERDE_FOLLAJE = (0x4B, 0x77, 0x3C)  # PANTONE 7742 C
VERDE_OLIVA = (0x4A, 0x53, 0x35)    # PANTONE 5743 C
CAFE_PIEDRA = (0x7C, 0x6E, 0x65)    # PANTONE 7531 C
CAFE_TIERRA = (0x63, 0x3A, 0x2E)    # PANTONE 4695 C
ARENA = (0xB2, 0xA8, 0x9C)          # PANTONE 7536 C
CREMA = (0xEA, 0xD3, 0xA8)          # PANTONE 7506 C
OCRE = (0xC6, 0x92, 0x14)           # PANTONE 7555 C
AMARILLO = (0xF3, 0xD5, 0x4E)       # PANTONE 7404 C

TEXTO = CREMA          # texto principal
ACENTO = AMARILLO      # cifras, etiquetas, URL
TINTA = (0x10, 0x22, 0x3C)  # AZUL_HONDO oscurecido para velos y paneles
X_DER = W - M          # todo el texto se alinea a la derecha

ESTILO = ("Estilo: ilustración editorial gráfica tipo afiche serigráfico, formas planas y grano visible, "
          "alto contraste. Usa exclusivamente esta paleta: azules #6BA4B8, #387D94 y #1B365D; verdes #6E8878, "
          "#4B773C y #4A5335; cafés #7C6E65, #633A2E y #B2A89C; amarillos #EAD3A8, #C69214 y #F3D54E. "
          "Nada de naranjo ni rojo. Predominio de azul profundo. "
          "Composición vertical 9:16 con zonas oscuras amplias arriba y abajo para poner texto. "
          "Sin texto, sin letras, sin números, sin logotipos, sin banderas, sin personas reconocibles. "
          "No fotorrealista: debe leerse claramente como ilustración.")
ESCENAS = {
    "extractivismo": "Un estero andino que baja desde una cordillera nevada hacia un valle; en las laderas, "
                     "terrazas geométricas de una mina de cobre a cielo abierto y tuberías; el agua del estero "
                     "baja turbia, teñida de verde oliva y ocre por metales disueltos.",
    "politicas": "El cauce canalizado de un río que atraviesa una gran ciudad latinoamericana al atardecer, "
                 "con riberas de hormigón, puentes y una silueta de edificios con la cordillera detrás; "
                 "el agua del río tiene un tono verdoso antinatural.",
    "vulnerabilidad": "Un río que sale de la ciudad y cruza barrios de casas bajas y campos de cultivo con "
                      "canales de riego; el agua verdosa y turbia se reparte por los canales hacia las huertas; "
                      "vista aérea suave, luz dorada.",
}


# ---------------------------------------------------------------- utilidades
def fuente(tam, negrita=False):
    """Textos: Liberation Sans (métrica Helvetica)."""
    nombre = "LiberationSans-Bold.ttf" if negrita else "LiberationSans-Regular.ttf"
    return ImageFont.truetype(os.path.join(AQUI, "fonts", nombre), tam)


def titular(tam, peso="bold"):
    """Encabezados: Jost (geométrica de la familia de Futura, licencia libre)."""
    nombre = "Jost_700Bold.ttf" if peso == "bold" else "Jost_600SemiBold.ttf"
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


def der(d, y, texto, f, color=TEXTO, xd=X_DER):
    """Escribe una línea alineada a la derecha en xd."""
    d.text((xd - d.textlength(texto, font=f), y), texto, font=f, fill=color)


def bloque(d, y, texto, f, color=TEXTO, xd=X_DER, ancho=W - 2 * M, interlineado=1.18, max_lineas=None):
    for ln in lineas_de(d, texto, f, ancho, max_lineas):
        der(d, y, ln, f, color, xd)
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
    """Fondo gráfico sin IA: cauce sinuoso sobre azul profundo, con la paleta del observatorio."""
    rnd = random.Random(semilla)
    im = Image.new("RGB", (W, H), AZUL_HONDO)
    d = ImageDraw.Draw(im)
    for y in range(H):  # degradado vertical azul hondo -> azul río -> oliva
        k = y / H
        if k < 0.6:
            c = tuple(int(a + (b - a) * (k / 0.6)) for a, b in zip(AZUL_HONDO, AZUL_RIO))
        else:
            c = tuple(int(a + (b - a) * ((k - 0.6) / 0.4)) for a, b in zip(AZUL_RIO, VERDE_OLIVA))
        d.line((0, y, W, y), fill=c)
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dc = ImageDraw.Draw(capa)
    trazos = ((CAFE_PIEDRA, 300, 70), (VERDE_SALVIA, 210, 90), (VERDE_FOLLAJE, 130, 150),
              (AZUL_MEDIO, 60, 200), (OCRE, 16, 220))
    for (color, ancho, alfa) in trazos:
        fase = rnd.random() * 6.28
        pts = [(W * 0.5 + 300 * math.sin(i / 340 + fase) + 90 * math.sin(i / 120 + fase * 2), i)
               for i in range(-40, H + 80, 40)]
        dc.line(pts, fill=color + (alfa,), width=ancho, joint="curve")
    capa = capa.filter(ImageFilter.GaussianBlur(9))
    im = Image.alpha_composite(im.convert("RGBA"), capa)
    grano = Image.effect_noise((W, H), 22).convert("L")
    return Image.blend(im.convert("RGB"), Image.merge("RGB", (grano, grano, grano)), 0.06)


def oscurecer(im, fuerza=0.55, desenfoque=0):
    if desenfoque:
        im = im.filter(ImageFilter.GaussianBlur(desenfoque))
    velo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dv = ImageDraw.Draw(velo)
    for y in range(H):  # más oscuro arriba y abajo, donde va el texto
        k = abs(y / H - 0.5) * 2
        dv.line((0, y, W, y), fill=TINTA + (int(255 * min(1, fuerza * (0.55 + 0.6 * k))),))
    return Image.alpha_composite(im.convert("RGBA"), velo)


def bandas(im):
    """Franjas oscuras degradadas arriba y abajo: el texto fijo siempre se lee."""
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dc = ImageDraw.Draw(capa)
    for y in range(0, TOP + 40):
        dc.line((0, y, W, y), fill=TINTA + (int(215 * (1 - y / (TOP + 40)) ** 0.7),))
    for y in range(BOTTOM - 60, H):
        dc.line((0, y, W, y), fill=TINTA + (int(235 * min(1, (y - BOTTOM + 60) / 120)),))
    return Image.alpha_composite(im, capa)


def sombra_der(d, y, texto, f, color, r=4, xd=X_DER):
    x = xd - d.textlength(texto, font=f)
    for dx, dy in ((r, r), (0, r), (r, 0)):
        d.text((x + dx, y + dy), texto, font=f, fill=TINTA)
    d.text((x, y), texto, font=f, fill=color)


def marco(base, n, fecha_txt, con_ia):
    im = bandas(base.copy())
    d = ImageDraw.Draw(im)
    f = titular(30)
    etiqueta = "OBSERVATORIO RÍO MAPOCHO"
    der(d, TOP - 108, etiqueta, f, TEXTO)
    xe = X_DER - d.textlength(etiqueta, font=f)
    d.rectangle((xe - 36, TOP - 96, xe - 14, TOP - 74), fill=ACENTO)
    d.text((M, TOP - 108), f"{n}/4", font=f, fill=ACENTO)
    lineas = [f"Boletín {fecha_txt} · Fuentes en {URL_OBS}",
              "Hecho con ayuda de IA para suplir labores en días festivos."]
    if con_ia:
        lineas.append("Ilustración generada con IA. No es una fotografía.")
    y = BOTTOM + 30
    for ln in lineas:
        der(d, y, ln, fuente(25), ARENA)
        y += 34
    return im, d


def panel(im, caja, alfa=205):
    capa = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(capa).rounded_rectangle(caja, radius=26, fill=TINTA + (alfa,))
    return Image.alpha_composite(im, capa)


def barra_der(d, y0, y1, color):
    """Filete vertical de acento en el borde derecho del panel."""
    d.rectangle((X_DER - 2, y0, X_DER + 8, y1), fill=color)


COLOR_TIPO = {"Comunicado oficial": AMARILLO, "Informe / reporte": OCRE, "Dato": OCRE,
              "Académico": AZUL_MEDIO, "Noticia": VERDE_SALVIA}


def slide_titulares(fondo, n, fecha_txt, items, titulo, con_ia):
    im, d = marco(fondo, n, fecha_txt, con_ia)
    y = TOP + 6
    der(d, y, titulo, titular(62), TEXTO)
    y += 100
    d.rectangle((X_DER - 120, y, X_DER, y + 8), fill=ACENTO)
    y += 46
    fm, ft = fuente(27, True), fuente(42, True)
    xd_txt = X_DER - 30
    for it in items:
        meta = f"{it['tipo'].upper()} · {it['medio']} · {hora_cl(it['fecha'])}"
        lm = lineas_de(d, meta, fm, W - 2 * M - 56, 2)
        lt = lineas_de(d, it["titulo"], ft, W - 2 * M - 56, 5)
        alto = 28 + len(lm) * 33 + 12 + len(lt) * 50 + 28
        if y + alto > BOTTOM - 10:
            break
        im = panel(im, (M - 8, y, W - M + 8, y + alto))
        d = ImageDraw.Draw(im)
        barra_der(d, y, y + alto, COLOR_TIPO.get(it["tipo"], VERDE_SALVIA))
        yy = y + 28
        for ln in lm:
            der(d, yy, ln, fm, COLOR_TIPO.get(it["tipo"], ACENTO) if it["tipo"] != "Noticia" else AMARILLO, xd_txt)
            yy += 33
        yy += 12
        for ln in lt:
            der(d, yy, ln, ft, TEXTO, xd_txt)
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
        # Solo cuenta lo publicado y detectado por primera vez en las últimas 3 horas.
        return f >= desde and v >= desde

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
    y = TOP + 34
    sombra_der(d, y, "RÍO", titular(90), ACENTO)
    y += 92
    tam = 196
    while d.textlength("MAPOCHO", font=titular(tam)) > W - 2 * M and tam > 80:
        tam -= 4
    sombra_der(d, y, "MAPOCHO", titular(tam), TEXTO, 6)
    y += int(tam * 1.16)
    sombra_der(d, y, f"Boletín · {fecha_txt} h", fuente(48, True), TEXTO, 3)
    yb = BOTTOM - 420
    im = panel(im, (M - 12, yb, W - M + 12, BOTTOM - 20), 215)
    d = ImageDraw.Draw(im)
    xd_p = X_DER - 20
    if hay_nuevas:
        n = str(len(recientes))
        fn = titular(200)
        der(d, yb + 2, n, fn, ACENTO, xd_p)
        xn = xd_p - d.textlength(n, font=fn) - 26
        bloque(d, yb + 64, "titulares nuevos publicados en las últimas 3 horas", fuente(42, True),
               xd=xn, ancho=xn - M - 20)
        conteo = {}
        for i in recientes:
            conteo[i["tipo"]] = conteo.get(i["tipo"], 0) + 1
        resumen = " · ".join(f"{c} {(PLURAL.get(k, k.lower()) if c > 1 else k.lower())}"
                             for k, c in sorted(conteo.items(), key=lambda x: PRIORIDAD.get(x[0], 9)))
        bloque(d, yb + 260, resumen, fuente(34), color=ARENA, xd=xd_p, ancho=W - 2 * M - 40, max_lineas=3)
    else:
        bloque(d, yb + 40, "Sin novedades nuevas en las últimas 3 horas.", titular(56), xd=xd_p, ancho=W - 2 * M - 40)
        bloque(d, yb + 230, "Repasamos lo último publicado por las fuentes.", fuente(38), color=ARENA,
               xd=xd_p, ancho=W - 2 * M - 40)
    guardar(im, os.path.join(carpeta, "slide-1.jpg"))

    # 2 y 3 · Titulares
    guardar(slide_titulares(f_texto, 2, fecha_txt, base[:3], "Lo que informan las fuentes", con_ia),
            os.path.join(carpeta, "slide-2.jpg"))
    guardar(slide_titulares(f_texto, 3, fecha_txt, resto, "Más novedades" if len(base) > 3 and hay_nuevas else "Publicado antes", con_ia),
            os.path.join(carpeta, "slide-3.jpg"))

    # 4 · Lectura CPE + aviso
    opciones = [p for p in papers["papers"] if p["eje"] == eje]
    paper = opciones[(t.hour // 3) % len(opciones)] if opciones else None
    im, d = marco(f_texto, 4, fecha_txt, con_ia)
    y = TOP + 6
    der(d, y, "Para leer la crisis", titular(68), TEXTO)
    y += 100
    der(d, y, papers["ejes"][eje]["nombre"].upper(), titular(34, "semi"), ACENTO)
    y += 72
    xd_t = X_DER - 32
    if paper:
        ft, fr = fuente(48, True), fuente(34)
        lt = lineas_de(d, paper["titulo"], ft, W - 2 * M - 64, 6)
        lr = lineas_de(d, paper["revista"], fr, W - 2 * M - 64, 2)
        alto = 40 + len(lt) * 58 + 18 + len(lr) * 42 + 40
        im = panel(im, (M - 8, y, W - M + 8, y + alto), 215)
        d = ImageDraw.Draw(im)
        barra_der(d, y, y + alto, ACENTO)
        yy = y + 40
        for ln in lt:
            der(d, yy, ln, ft, TEXTO, xd_t)
            yy += 58
        yy += 18
        for ln in lr:
            der(d, yy, ln, fr, OCRE, xd_t)
            yy += 42
        y += alto + 30
    im = panel(im, (M - 8, y - 6, W - M + 8, min(BOTTOM - 70, y + 480)), 200)
    d = ImageDraw.Draw(im)
    y += 28
    xd_b, an_b = X_DER - 24, W - 2 * M - 48
    if paper:
        y = bloque(d, y, "Publicación del Centro Producción del Espacio. No trata este derrame en particular; "
                         "ofrece herramientas para interpretarlo.", fuente(32), color=ARENA, xd=xd_b, ancho=an_b,
                   max_lineas=3) + 44
    y = bloque(d, y, "Todas las fuentes, enlazadas:", fuente(40), xd=xd_b, ancho=an_b, max_lineas=1) + 4
    y = bloque(d, y, URL_OBS, fuente(44, True), color=ACENTO, xd=xd_b, ancho=an_b, max_lineas=2) + 44
    bloque(d, y, "Este reporte fue realizado con ayuda de inteligencia artificial para suplir labores durante "
                 "los días festivos. Los titulares reproducen a sus fuentes originales.", fuente(31),
           color=ARENA, xd=xd_b, ancho=an_b, max_lineas=5)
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
