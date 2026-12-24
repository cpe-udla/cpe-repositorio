#!/usr/bin/env python3
"""Abre las copias cifradas y las deja como archivos de texto en tu computador.

Uso:  python3 scripts/observatorio/leer_respaldos.py [carpeta de salida] [clave privada]
Antes, actualiza tu copia del repositorio (git pull).
"""
import gzip, json, os, subprocess, sys

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CASA = os.path.expanduser("~/Developer")
salida = sys.argv[1] if len(sys.argv) > 1 else os.path.join(CASA, "cpe-respaldos-legibles")
clave = sys.argv[2] if len(sys.argv) > 2 else os.path.join(CASA, "cpe-observatorio-clave", "respaldo_privado.pem")
if not os.path.exists(clave):
    sys.exit("No está la clave privada en " + clave)

n = 0
for carpeta, _, archivos in os.walk(os.path.join(RAIZ, "respaldos")):
    for a in sorted(archivos):
        if not a.endswith(".cms"):
            continue
        destino = os.path.join(salida, os.path.basename(carpeta), a[:-4] + ".txt")
        if os.path.exists(destino):
            continue
        claro = subprocess.run(["openssl", "cms", "-decrypt", "-binary", "-inform", "DER",
                                "-in", os.path.join(carpeta, a), "-inkey", clave],
                               capture_output=True, check=True).stdout
        r = json.loads(gzip.decompress(claro))
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        cabecera = "".join(f"{k}: {r[k]}\n" for k in ("titular", "medio", "url", "publicado", "capturado"))
        if "texto" in r:
            open(destino, "w", encoding="utf-8").write(cabecera + "\n" + r["texto"] + "\n")
        else:
            open(destino, "w", encoding="utf-8").write(cabecera + "(documento no textual, guardado aparte)\n")
            open(destino[:-4] + ".bin", "wb").write(bytes.fromhex(r["bytes_hex"]))
        n += 1
print(n, "copias nuevas en", salida)
