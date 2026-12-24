#!/usr/bin/env python3
"""Respaldo de las publicaciones registradas por el observatorio y detección de cambios.

Para cada titular del archivo busca la página de origen, extrae su texto y guarda una copia
CIFRADA en respaldos/<id>/<fecha>.cms cada vez que el texto es distinto al de la copia anterior.
Los textos son de terceros: el repositorio es público y por eso no se guardan legibles.
Solo se abren con la clave privada (ver leer_respaldos.py).

En data/versiones.json (público) quedan la dirección original, las fechas y una huella del texto.

Uso:  python scripts/observatorio/respaldos.py [máximo de páginas] [--todo]
"""
import concurrent.futures, gzip, hashlib, html, json, os, re, subprocess, sys, threading, time
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
DATA = os.path.join(RAIZ, "docs", "observatorio-mapocho", "data")
COPIAS = os.path.join(RAIZ, "respaldos")
CERTIFICADO = os.path.join(AQUI, "respaldo_publico.pem")
TEMA = re.compile(r"mapocho|bronces|anglo ?american|manganeso|ars[ée]nic|estero|maipo", re.I)
BLOQUEO = re.compile(r"captcha|access denied|you reached this page|just a moment|verifica que eres|are you a robot", re.I)
AGENTE = {"User-Agent": "Mozilla/5.0 (Observatorio CPE-UDLA)"}


def abrir(url, datos=None, cabeceras=None):
    req = urllib.request.Request(url, data=datos, headers={**AGENTE, **(cabeceras or {})})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read(4_000_000), r.headers.get_content_type(), r.headers.get_content_charset(), r.geturl()


def direccion_original(url):
    """Los enlaces de Google News son intermedios: se obtiene la dirección del medio."""
    if "news.google.com" not in url:
        return url
    ident = url.split("/articles/")[1].split("?")[0]
    pagina = abrir("https://news.google.com/articles/" + ident)[0].decode("utf-8", "ignore")
    firma = re.search(r'data-n-a-sg="([^"]+)"', pagina).group(1)
    hora = re.search(r'data-n-a-ts="([^"]+)"', pagina).group(1)
    pedido = ["Fbv4je", '["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
                        '"X","X",1,[1,1,1],1,1,null,0,0,null,0],"%s",%s,"%s"]' % (ident, hora, firma)]
    r = abrir("https://news.google.com/_/DotsSplashUi/data/batchexecute",
              urllib.parse.urlencode({"f.req": json.dumps([[pedido]])}).encode(),
              {"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})[0].decode("utf-8", "ignore")
    return json.loads(json.loads(r.split("\n\n")[1])[0][2])[1]


# Google corta las consultas si se piden muchas direcciones seguidas: de a una, pocas por corrida.
TURNO = threading.Lock()
CUPO = {"quedan": 60}


def resolver(url):
    if "news.google.com" not in url:
        return url
    with TURNO:
        if CUPO["quedan"] <= 0:
            return None
        CUPO["quedan"] -= 1
        time.sleep(2)
        try:
            return direccion_original(url)
        except urllib.error.HTTPError as x:
            if x.code == 429:
                CUPO["quedan"] = 0
                return None
            raise


def limpio(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def cuerpo_declarado(nodo):
    """Texto que la propia página declara como cuerpo del artículo (JSON-LD)."""
    if isinstance(nodo, dict):
        if isinstance(nodo.get("articleBody"), str):
            return nodo["articleBody"]
        nodo = list(nodo.values())
    if isinstance(nodo, list):
        for x in nodo:
            r = cuerpo_declarado(x)
            if r:
                return r
    return ""


def extraer(pagina):
    titulo = re.search(r"<title[^>]*>(.*?)</title>", pagina, re.S | re.I)
    titulo = limpio(titulo.group(1)) if titulo else ""
    for bloque in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', pagina, re.S | re.I):
        try:
            cuerpo = cuerpo_declarado(json.loads(bloque.strip()))
        except ValueError:
            continue
        if len(cuerpo) > 400:
            return titulo, limpio(cuerpo)
    h = re.sub(r"<(script|style|noscript|nav|aside|footer|header|form|figure)\b.*?</\1>", " ", pagina, flags=re.S | re.I)
    h = re.sub(r"<a\b[^>]*>(?:(?!</a>).)*?<p\b(?:(?!</a>).)*</a>", " ", h, flags=re.S | re.I)  # tarjetas de otras notas
    articulos = re.findall(r"<article\b.*?</article>", h, re.S | re.I)
    zona = max(articulos, key=len) if articulos else h
    if len(re.findall(r"<p[\s>]", zona)) < 3:
        zona = h
    parrafos = []
    for bruto in re.findall(r"<p(?:\s[^>]*)?>(.*?)</p>", zona, re.S | re.I):
        p = limpio(bruto)
        enlazado = sum(len(limpio(a)) for a in re.findall(r"<a\b[^>]*>(.*?)</a>", bruto, re.S | re.I))
        if p and enlazado < 0.7 * len(p):  # los párrafos que son solo un enlace son recomendados
            parrafos.append(p)
    ruido = re.compile(r"^(lee |te puede|revisa |suscr|s[íi]guenos|copyright|©|todos los derechos)", re.I)
    return titulo, "\n".join(p for p in parrafos if len(p) >= 60 and not ruido.match(p))


def cifrar(datos, ruta):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    subprocess.run(["openssl", "cms", "-encrypt", "-binary", "-aes-256-cbc", "-outform", "DER",
                    "-out", ruta, CERTIFICADO], input=gzip.compress(datos), check=True)


def revisar(item, estado, ahora):
    e = dict(estado)
    e["revisado"] = ahora.isoformat()
    try:
        e["original"] = e.get("original") or resolver(item["url"])
        if not e["original"]:
            return item["id"], estado  # queda pendiente para la corrida siguiente
        cuerpo, tipo, juego, _ = abrir(e["original"])
        if tipo == "text/html":
            titulo, texto = extraer(cuerpo.decode(juego or "utf-8", "ignore"))
            if len(texto) < 300:
                raise ValueError("sin texto extraíble")
            if BLOQUEO.search(titulo + texto[:600]) or not TEMA.search(titulo + texto):
                raise ValueError("la página entregada no es la nota")
            contenido = titulo + "\n\n" + texto
        else:
            contenido = None
        huella = hashlib.sha256(contenido.encode() if contenido else cuerpo).hexdigest()
        if huella != e.get("huella"):
            marca = ahora.strftime("%Y-%m-%dT%H%M%SZ")
            registro = {"url": e["original"], "medio": item["medio"], "titular": item["titulo"],
                        "publicado": item["fecha"], "capturado": ahora.isoformat(), "tipo": tipo}
            if contenido:
                registro["texto"] = contenido
            else:
                registro["bytes_hex"] = cuerpo.hex()
            cifrar(json.dumps(registro, ensure_ascii=False).encode(),
                   os.path.join(COPIAS, item["id"], marca + ".cms"))
            if e.get("huella"):
                e.setdefault("cambios", []).append(ahora.isoformat())
            e["huella"] = huella
            e["copias"] = e.get("copias", 0) + 1
        e.pop("error", None)
        e.pop("fallos", None)
    except Exception as x:  # una página caída o cerrada no detiene el resto
        e["error"] = type(x).__name__
        e["fallos"] = e.get("fallos", 0) + 1
    return item["id"], e


def pendiente(item, e, ahora):
    if not e.get("revisado"):
        return True
    desde = ahora - datetime.fromisoformat(e["revisado"])
    if e.get("fallos", 0) >= 3 or not e.get("huella"):
        return desde >= timedelta(hours=24)
    reciente = ahora - datetime.fromisoformat(item["fecha"]) < timedelta(hours=48)
    return desde >= timedelta(hours=3 if reciente else 24)


def main():
    maximo = next((int(a) for a in sys.argv[1:] if a.isdigit()), 100)
    ahora = datetime.now(timezone.utc)
    items = json.load(open(os.path.join(DATA, "archivo.json"), encoding="utf-8"))["items"]
    ruta = os.path.join(DATA, "versiones.json")
    try:
        estados = json.load(open(ruta, encoding="utf-8"))["items"]
    except FileNotFoundError:
        estados = {}
    cola = [i for i in items if "--todo" in sys.argv or pendiente(i, estados.get(i["id"], {}), ahora)]
    cola.sort(key=lambda i: (bool(estados.get(i["id"], {}).get("revisado")), -datetime.fromisoformat(i["fecha"]).timestamp()))
    cola = cola[:maximo]
    with concurrent.futures.ThreadPoolExecutor(6) as grupo:
        for ident, e in grupo.map(lambda i: revisar(i, estados.get(i["id"], {}), ahora), cola):
            if e:
                estados[ident] = e
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"actualizado": ahora.isoformat(), "items": estados}, f, ensure_ascii=False, indent=1, sort_keys=True)
    con = sum(1 for e in estados.values() if e.get("huella"))
    cambios = sum(1 for i, e in estados.items() if ahora.isoformat() in e.get("cambios", []))
    print(f"Respaldos: {len(cola)} en turno · {con} de {len(items)} con copia · {cambios} con texto modificado")


if __name__ == "__main__":
    main()
