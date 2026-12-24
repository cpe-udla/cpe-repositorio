#!/usr/bin/env python3
"""¿Toca generar historias? Sale con 0 si toca y con 1 si no.

Toca en las horas 00, 03, 06 … de Chile, siempre que el bloque de 3 horas en curso
no tenga ya un boletín en data/historias.json. Evita publicar dos veces en Instagram
cuando coinciden el reloj, el horario de GitHub o una corrida manual.
"""
import json, os, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

CL = ZoneInfo("America/Santiago")
IDX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..",
                   "docs", "observatorio-mapocho", "data", "historias.json")


def bloque(t):
    t = t.astimezone(CL)
    return t.date(), t.hour // 3


def toca(ahora, historias):
    if ahora.astimezone(CL).hour % 3:
        return False
    return all(bloque(datetime.fromisoformat(h["generado"])) != bloque(ahora) for h in historias)


if __name__ == "__main__":
    try:
        with open(IDX, encoding="utf-8") as f:
            historias = json.load(f)["historias"]
    except FileNotFoundError:
        historias = []
    si = toca(datetime.now(timezone.utc), historias)
    print("Toca boletín." if si else "No toca boletín en esta corrida.")
    sys.exit(0 if si else 1)
