#!/usr/bin/env python3
"""Genera data/mapa.json para la cartografía del Observatorio (se corre a mano).

Geografía: OpenStreetMap (ODbL) vía Overpass. Altitudes: Open-Meteo (Copernicus DEM, 90 m).
Muestras: reporte del titular del 3-12-2026 (SNIFA), transcripción del CPE.
Requiere shapely.  Uso: python cartografia.py [carpeta_cache]
"""
import heapq, json, math, os, sys, tempfile, time, urllib.parse, urllib.request
from shapely.affinity import scale
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, "..", "..", "docs", "observatorio-mapocho", "data", "mapa.json")
CACHE = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
B = "-33.80,-71.10,-33.05,-70.15"
CONSULTAS = {
    "agua": f'(way[waterway~"river|stream"][name~"Mapocho|San Francisco|Yerba Loca|Molina|Maipo"]({B}););out geom;',
    "alto": "way[waterway](-33.23,-70.40,-33.13,-70.28);out geom;",
    "comunas": f"relation[boundary=administrative][admin_level=8]({B});out geom;",
    "agro": f'way[waterway=river][name~"Mapocho"]({B})->.r;(way(around.r:2000)[landuse~"^(farmland|orchard|vineyard)$"];);out geom;',
}
FUENTE_MUESTRAS = "https://snifa.sma.gob.cl/General/Descargar/2071300009351"
# código, punto, este, norte (UTM 19S), pH, Mn total, Mn disuelto (mg/L), rama
ESTACIONES = [
    ("SF-VTO", "Túnel Ortiga", 375389, 6327676, 5.33, 174, 165, "principal"),
    ("SF-PMS", "Paso Marchant", 374713, 6320280, 5.42, 121, 118, "principal"),
    ("SF-AYL", "San Francisco antes del Yerba Loca", 373058, 6310089, 4.67, 48.86, 42.96, "principal"),
    ("YL-ASF", "Yerba Loca antes del San Francisco", 373067, 6309680, 5.97, 1.51, 0.542, "afluente"),
    ("RM-LA", "Mapocho en Los Almendros", 369942, 6306389, 5.59, 18.73, 15.13, "principal"),
]


def bajar(nombre, url, datos=None):
    ruta = os.path.join(CACHE, nombre + ".json")
    if not os.path.exists(ruta):
        req = urllib.request.Request(url, data=datos, headers={"User-Agent": "cartografia-observatorio/1.0"})
        with urllib.request.urlopen(req, timeout=200) as r:
            cuerpo = r.read()
        json.loads(cuerpo)
        with open(ruta, "wb") as f:
            f.write(cuerpo)
        time.sleep(8)
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def osm(nombre):
    q = "[out:json][timeout:170];" + CONSULTAS[nombre]
    return bajar(nombre, "https://overpass-api.de/api/interpreter",
                 urllib.parse.urlencode({"data": q}).encode())["elements"]


def utm19s(e, n):
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f); ep = e2 / (1 - e2)
    x, m = e - 500000, (n - 10000000) / k0
    mu = m / (a * (1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    p = (mu + (3*e1/2 - 27*e1**3/32) * math.sin(2*mu) + (21*e1**2/16 - 55*e1**4/32) * math.sin(4*mu)
         + (151*e1**3/96) * math.sin(6*mu))
    c, t = ep * math.cos(p)**2, math.tan(p)**2
    nu = a / math.sqrt(1 - e2 * math.sin(p)**2)
    r = a * (1 - e2) / (1 - e2 * math.sin(p)**2)**1.5
    d = x / (nu * k0)
    lat = p - (nu * math.tan(p) / r) * (d**2/2 - (5 + 3*t + 10*c - 4*c**2 - 9*ep) * d**4/24
                                       + (61 + 90*t + 298*c + 45*t**2 - 252*ep - 3*c**2) * d**6/720)
    lon = (d - (1 + 2*t + c) * d**3/6 + (5 - 2*c + 28*t - 3*c**2 + 8*ep + 24*t**2) * d**5/120) / math.cos(p)
    return round(math.degrees(lon) - 69, 5), round(math.degrees(lat), 5)


KX, KY = 111.32 * math.cos(math.radians(-33.45)), 110.95


def km(a, b):
    return math.hypot((a[0] - b[0]) * KX, (a[1] - b[1]) * KY)


def pts(g):
    return [(round(p["lon"], 5), round(p["lat"], 5)) for p in g]


def lista(linea):
    return [[round(x, 4), round(y, 4)] for x, y in linea]


def main():
    aguas = list({w["id"]: w for w in osm("agua") + osm("alto") if w.get("geometry")}.values())
    est = [dict(zip(("codigo", "nombre"), s[:2]), lonlat=utm19s(s[2], s[3]), ph=s[4],
                mn=s[5], mn_dis=s[6], rama=s[7]) for s in ESTACIONES]

    # Recorrido del agua: camino más corto desde SF-VTO hasta el extremo poniente del Mapocho.
    red = {}
    for w in aguas:
        p = pts(w["geometry"])
        for a, b in zip(p, p[1:]):
            red.setdefault(a, []).append(b); red.setdefault(b, []).append(a)
    ini = min(red, key=lambda n: km(n, est[0]["lonlat"]))
    fin = min((n for w in aguas if w.get("tags", {}).get("name") == "Río Mapocho" for n in pts(w["geometry"])),
              key=lambda n: n[0])
    cola, visto = [(0, ini, [ini])], set()
    while cola:
        d, n, camino = heapq.heappop(cola)
        if n == fin:
            break
        if n in visto:
            continue
        visto.add(n)
        for v in red[n]:
            if v not in visto:
                heapq.heappush(cola, (d + km(n, v), v, camino + [v]))
    else:
        sys.exit("La red hídrica no conecta los extremos")

    acum = [0.0]
    for a, b in zip(camino, camino[1:]):
        acum.append(acum[-1] + km(a, b))
    idx = sorted({min(range(len(acum)), key=lambda i: abs(acum[i] - acum[-1] * k / 99)) for k in range(100)})
    alt = bajar("altitud", "https://api.open-meteo.com/v1/elevation?" + urllib.parse.urlencode({
        "latitude": ",".join(str(camino[i][1]) for i in idx),
        "longitude": ",".join(str(camino[i][0]) for i in idx)}))["elevation"]
    perfil = [{"km": round(acum[i], 2), "alt": round(a), "lonlat": list(camino[i])} for i, a in zip(idx, alt)]
    for e in est:
        i = min(range(len(camino)), key=lambda i: km(camino[i], e["lonlat"]))
        e["km"] = round(acum[i], 1) if e["rama"] == "principal" else None

    recorrido = LineString(camino)
    agro = unary_union([Polygon(pts(w["geometry"])).buffer(0) for w in osm("agro") if len(w.get("geometry", [])) > 3])

    # Solo cuenta la parte de cada predio que cae a menos de 2 km del Mapocho (recorte en kilómetros).
    cauce = unary_union([LineString(pts(w["geometry"])) for w in aguas if w.get("tags", {}).get("name") == "Río Mapocho"])
    franja = scale(scale(cauce, KX, KY, origin=(0, 0)).buffer(2.0), 1 / KX, 1 / KY, origin=(0, 0))
    agro = agro.intersection(franja)

    comunas = []
    for r in osm("comunas"):
        lineas = [LineString(pts(m["geometry"])) for m in r.get("members", [])
                  if m.get("role") == "outer" and m.get("geometry")]
        polis = list(polygonize(unary_union(lineas))) if lineas else []
        if not polis:
            continue
        g = unary_union(polis)
        if not g.buffer(0.004).intersects(recorrido):
            continue
        ha = g.intersection(agro).area * KX * KY * 100
        partes = getattr(g.simplify(0.0012), "geoms", [g.simplify(0.0012)])
        c = g.representative_point()
        comunas.append({"nombre": r["tags"]["name"], "centro": [round(c.x, 4), round(c.y, 4)],
                        "agro_ha": round(ha), "anillos": [lista(p.exterior.coords) for p in partes]})

    rios = []
    for w in aguas:
        n = w.get("tags", {}).get("name")
        if n and not n.startswith(("Canal", "Quebrada")) and any(
                k in n for k in ("Mapocho", "Maipo", "Yerba Loca", "Molina", "San Francisco", "Dolores")):
            rios.append({"nombre": n, "linea": lista(LineString(pts(w["geometry"])).simplify(0.0004).coords)})

    agro_s = [lista(p.simplify(0.0006).exterior.coords) for p in getattr(agro, "geoms", [agro])
              if p.area * KX * KY > 0.04]

    mapa = {
        "recorrido": lista(recorrido.simplify(0.0003).coords),
        "largo_km": round(acum[-1], 1), "perfil": perfil, "estaciones": est,
        "fuente_muestras": FUENTE_MUESTRAS, "comunas": comunas, "rios": rios, "agro": agro_s,
        "lugares": [
            {"tipo": "faena", "nombre": "Faena Los Bronces (Anglo American)", "lonlat": [-70.2863, -33.1461],
             "nota": "Ubicación de referencia de la faena; no señala el punto de descarga."},
            {"tipo": "planta", "nombre": "Planta de agua potable San Enrique", "lonlat": [-70.4795, -33.3631],
             "nota": "Planta que capta agua del Mapocho."},
            {"tipo": "foto", "nombre": "Puente San Enrique", "lonlat": [-70.4877, -33.3631],
             "img": "img/san-enrique-s.jpg", "nota": "Foto del 23 dic 2026, 10:30. Ubicación aproximada."},
            {"tipo": "foto", "nombre": "Puente Padre Letelier", "lonlat": [-70.6115, -33.4197],
             "img": "img/padre-letelier-s.jpg", "nota": "Foto del 23 dic 2026, 11:13."},
        ],
    }
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(mapa, f, ensure_ascii=False, separators=(",", ":"))
    print(f"recorrido {mapa['largo_km']} km · {len(comunas)} comunas · {len(agro_s)} polígonos agrícolas")
    for e in est:
        print(e["codigo"], e["lonlat"], e["km"], "dist. al cauce km:",
              round(min(km(n, e["lonlat"]) for n in red), 2))
    print("alt", perfil[0]["alt"], "->", perfil[-1]["alt"])
    print([(c["nombre"], c["agro_ha"]) for c in comunas])


if __name__ == "__main__":
    main()
