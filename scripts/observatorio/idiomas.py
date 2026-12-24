#!/usr/bin/env python3
"""Genera las versiones en otros idiomas del Observatorio del río Mapocho.

Uso (desde la raíz del repositorio):  python3 scripts/observatorio/idiomas.py
Volver a correrlo si cambian docs/observatorio-mapocho/index.html o los textos de idiomas/.
Las traducciones de citas, contexto, mapa y videos se editan en idiomas/textos_*.py.
Los titulares, las historias y los títulos de publicaciones quedan en su idioma original.
"""
import json
import pathlib
import re

AQUI = pathlib.Path(__file__).resolve().parent
DOCS = AQUI.parents[1] / "docs"
OBS = DOCS / "observatorio-mapocho"
IDIOMAS = ["en", "fr", "pt", "zh", "ru", "ar"]
Y = {"en": " and ", "fr": " et ", "pt": " e ", "zh": " 和 ", "ru": " и ", "ar": " و"}


def cargar(nombre):
    ns = {}
    exec((AQUI / "idiomas" / nombre).read_text(encoding="utf-8"), ns)
    return ns


PAGINA = cargar("textos_pagina.py")["FILAS"]
OTROS = cargar("textos_js.py")["FILAS"] + cargar("textos_contenido.py")["FILAS"]
PARRAFOS = cargar("textos_html.py")["PARRAFOS"]
CITAS = cargar("textos_citas.py")["CITAS"]


def uno(patron, texto):
    m = re.search(patron, texto, re.S)
    if not m:
        raise SystemExit(f"No se encontró: {patron}")
    return m.group(0)


def traducir_main(main, dic, k):
    for inicio, versiones in PARRAFOS.items():
        main, n = re.subn(
            r'(<p class="obs-aviso">)' + re.escape(inicio) + r".*?(</p>)",
            lambda m: m.group(1) + versiones[k] + m.group(2), main, flags=re.S)
        if n != 1:
            raise SystemExit(f"Párrafo no encontrado: {inicio}")
    usados = set()

    def buscar(s):
        limpio = s.strip()
        prefijo = "▲ " if limpio.startswith("▲ ") else ""
        clave = limpio[len(prefijo):]
        if clave not in dic:
            return s
        usados.add(clave)
        return s.replace(limpio, prefijo + dic[clave])

    partes = re.split(r"(<[^>]+>)", main)
    for i, p in enumerate(partes):
        if p.startswith("<"):
            partes[i] = re.sub(r'((?:alt|aria-label)=")([^"]*)(")',
                               lambda m: m.group(1) + buscar(m.group(2)) + m.group(3), p)
        else:
            partes[i] = buscar(p)
    faltan = [f[0] for f in PAGINA if f[0] not in usados]
    if faltan:
        raise SystemExit(f"Textos que ya no están en la página en español: {faltan}")
    return "".join(partes)


def generar(es, lang, k):
    base = "../observatorio-mapocho/"
    plantilla = (DOCS / lang / "index.html").read_text(encoding="utf-8")
    dic = {f[0]: f[k + 1] for f in PAGINA}
    barra = plantilla[plantilla.index('  <button class="menu-toggle"'):plantilla.index("<main")]
    nav = uno(r'<nav class="nav".*?</nav>', barra)
    nuevo_nav = nav.replace(' class="active"', "")
    nuevo_nav = re.sub(r'href="(?:\.\./observatorio-mapocho/index\.html|observatorio\.html)"',
                       'href="observatorio.html" class="active"', nuevo_nav)
    barra = barra.replace(nav, nuevo_nav)
    selector = uno(r'<div class="side-lang">.*?</div>', barra)
    nuevo = selector.replace('href="index.html"', 'href="observatorio.html"')
    nuevo = nuevo.replace('href="../index.html"', f'href="{base}index.html"')
    nuevo = re.sub(r'href="\.\./(\w\w)/index\.html"', r'href="../\1/observatorio.html"', nuevo)
    barra = barra.replace(selector, nuevo)

    cabeza = es[:es.index("<body")]
    cabeza = cabeza.replace('<html lang="es" dir="ltr">', uno(r"<html [^>]*>", plantilla))
    sitio = uno(r"<title>.*?</title>", plantilla)[7:-8].split("—")[-1].strip()
    titulo = dic["Observatorio del río Mapocho"]
    cabeza = re.sub(r"<title>.*?</title>", f"<title>{titulo} — {sitio}</title>", cabeza)
    desc = next(v for v in PARRAFOS["Metodología:"]) and dic[
        "Registro abierto de noticias, comunicados oficiales, informes y datos sobre la crisis por las descargas de la faena Los Bronces al estero San Francisco y al río Mapocho, puesto en diálogo con la investigación del CPE sobre extractivismo, políticas del espacio y vulnerabilidad territorial."]
    cabeza = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), cabeza)
    cabeza = cabeza.replace('href="observatorio.css', f'href="{base}observatorio.css')

    main = es[es.index("<main"):es.index("</main>")]
    pie = main[main.index('<footer class="footer">'):main.index("</footer>") + 9]
    main = main.replace(pie, "@@PIE@@")
    main = traducir_main(main, dic, k)
    main = main.replace("@@PIE@@", uno(r'<footer class="footer">.*?</footer>', plantilla))
    main = main.replace('src="img/', f'src="{base}img/')

    resto = es[es.index("</main>"):]
    resto = re.sub(r'<script src="(?!\.\./)', f'<script src="{base}', resto)
    resto = resto.replace(f'<script src="{base}i18n.js', f'<script src="{base}i18n/{lang}.js"></script>\n<script src="{base}i18n.js')
    cuerpo = uno(r"<body[^>]*>", plantilla)
    pagina = (cabeza + cuerpo + "\n<!-- Página generada por scripts/observatorio/idiomas.py: no editar a mano. -->\n"
              "<!-- ZONA-DIALECTICA:INICIO -->\n" + barra + main + "</main>" + resto.replace("</main>", "", 1))
    (DOCS / lang / "observatorio.html").write_text(pagina, encoding="utf-8")

    txt = {f[0]: f[k + 1] for f in PAGINA + OTROS}
    citas = {clave: v[k] for clave, v in CITAS.items() if v[k]}
    (OBS / "i18n").mkdir(exist_ok=True)
    (OBS / "i18n" / f"{lang}.js").write_text(
        "/* Generado por scripts/observatorio/idiomas.py */\n"
        f"window.OBS_TXT={json.dumps(txt, ensure_ascii=False)};\n"
        f"window.OBS_CITAS={json.dumps(citas, ensure_ascii=False)};\n"
        f"window.OBS_Y={json.dumps(Y[lang], ensure_ascii=False)};\n", encoding="utf-8")

    # El menú de las demás páginas del idioma apunta al observatorio traducido.
    for p in (DOCS / lang).glob("*.html"):
        if p.name != "observatorio.html":
            h = p.read_text(encoding="utf-8")
            nuevo_h = h.replace('href="../observatorio-mapocho/index.html"', 'href="observatorio.html"')
            if nuevo_h != h:
                p.write_text(nuevo_h, encoding="utf-8")


if __name__ == "__main__":
    es = (OBS / "index.html").read_text(encoding="utf-8")
    for k, lang in enumerate(IDIOMAS):
        generar(es, lang, k)
        print("generado", lang)
