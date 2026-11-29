#!/usr/bin/env python3
"""Registra la tasa del dólar contra el peso colombiano, una línea por lectura.

El MCP de Belo no tiene histórico de tasas: da un precio puntual. La gráfica de
días que queremos necesita una serie, y una serie solo se puede construir hacia
adelante. Por eso esto corre desde ya, aunque el resto no esté.

La fuente es el precio público de Belo, sin autenticación:
    https://api.belo.app/public/price

    ask  = lo que te cuesta comprar un dólar
    bid  = lo que te pagan si lo vendes
    el viaje de ida y vuelta cuesta el spread

Uso:
    python3 tasa.py              # una lectura, la anexa
    python3 tasa.py --ver 20     # las últimas 20
"""

import json
import sys
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

FUENTE = "https://api.belo.app/public/price"
PAR = "USDT/COLt"
ARCHIVO = Path(__file__).parent / "datos" / "tasa.jsonl"


def leer() -> dict:
    # urllib no manda User-Agent y el borde del servicio responde 403 sin uno.
    # Nos identificamos con el nombre del cliente, no con el de un navegador.
    pedido = urllib.request.Request(FUENTE, headers={
        "User-Agent": "reparto/1.0 (registrador de tasa, hackathon 30X)",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(pedido, timeout=30) as r:
        precios = json.load(r)
    for p in precios:
        if isinstance(p, dict) and p.get("pairCode") == PAR:
            # cadenas decimales de punta a punta, como todo lo que es plata
            bid, ask = Decimal(p["bid"]), Decimal(p["ask"])
            return {
                "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "par": PAR,
                "compra": str(ask.quantize(Decimal("0.01"))),
                "venta": str(bid.quantize(Decimal("0.01"))),
                "medio": str(((ask + bid) / 2).quantize(Decimal("0.01"))),
                "ida_y_vuelta_pct": str(Decimal(p["spread"]).quantize(Decimal("0.001"))),
            }
    raise SystemExit(f"El precio público ya no trae {PAR}.")


def anexar(fila: dict) -> None:
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    with ARCHIVO.open("a", encoding="utf-8") as f:
        f.write(json.dumps(fila, ensure_ascii=False) + "\n")


def ultimas(n: int) -> None:
    if not ARCHIVO.exists():
        print("Todavía no hay ninguna lectura.")
        return
    filas = ARCHIVO.read_text(encoding="utf-8").splitlines()[-n:]
    for l in filas:
        d = json.loads(l)
        print(f"  {d['ts'][:16].replace('T', ' ')}  compra {d['compra']:>10}"
              f"  venta {d['venta']:>10}  ida y vuelta {d['ida_y_vuelta_pct']}%")
    print(f"\n{len(ARCHIVO.read_text(encoding='utf-8').splitlines())} lecturas guardadas.")


if __name__ == "__main__":
    if "--ver" in sys.argv:
        i = sys.argv.index("--ver")
        ultimas(int(sys.argv[i + 1]) if len(sys.argv) > i + 1 else 20)
    else:
        f = leer()
        anexar(f)
        print(f"{f['ts'][:16].replace('T', ' ')}  comprar un dólar cuesta {f['compra']} "
              f"· venderlo paga {f['venta']} · ida y vuelta {f['ida_y_vuelta_pct']}%")
