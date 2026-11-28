#!/usr/bin/env python3
"""Reparto — ledger de bolsillos sobre una sola cuenta de Belo.

Las cantidades viajan como cadenas decimales de punta a punta: Belo las entrega
así, y pasarlas por float pierde plata. Adentro se usan Decimal; nunca float.

El saldo libre no se guarda. Es el saldo real de Belo menos todo lo comprometido,
y se calcula cada vez. Guardarlo sería tener dos verdades.

Uso:
    python3 reparto.py init
    python3 reparto.py saldo 5000000        # lo que el agente leyó de Belo
    python3 reparto.py proponer 5000000
    python3 reparto.py aprobar
    python3 reparto.py estado
    python3 reparto.py pagar Ana 1200000
    python3 reparto.py servir
"""

import json
import os
import secrets
import sqlite3
import sys
from datetime import datetime, timezone
from decimal import Decimal, ROUND_DOWN
from pathlib import Path

RAIZ = Path(__file__).parent
BD = Path(os.environ.get("REPARTO_DB") or RAIZ / "reparto.db")
REGLAS = Path(os.environ.get("REPARTO_REGLAS") or RAIZ / "reglas.json")

ESQUEMA = """
CREATE TABLE IF NOT EXISTS bolsillos (
    nombre TEXT PRIMARY KEY,
    moneda TEXT NOT NULL,
    comprometido TEXT NOT NULL DEFAULT '0'
);
CREATE TABLE IF NOT EXISTS movimientos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    bolsillo TEXT NOT NULL,
    monto TEXT NOT NULL,           -- positivo entra al bolsillo, negativo sale
    motivo TEXT NOT NULL,
    regla TEXT,
    persona TEXT,
    belo_tx TEXT                   -- id de la transacción de Belo, si la hubo
);
CREATE TABLE IF NOT EXISTS personas (
    nombre TEXT PRIMARY KEY,
    pais TEXT NOT NULL,
    belotag TEXT NOT NULL,
    moneda TEXT NOT NULL,
    token TEXT UNIQUE          -- su enlace privado; el nombre es adivinable
);
CREATE TABLE IF NOT EXISTS estado (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
-- Una corrida de pago, desde que se planea hasta que Belo la confirma.
CREATE TABLE IF NOT EXISTS pagos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    persona TEXT NOT NULL,
    belotag TEXT NOT NULL,
    moneda TEXT NOT NULL,
    monto TEXT NOT NULL,
    estado TEXT NOT NULL,      -- planeado | cotizado | esperando | pagado | fallido
    comision TEXT,
    vence TEXT,
    belo_tx TEXT,
    nota TEXT
);
-- Los movimientos de Belo ya procesados. Sin esto, leer el historial dos veces
-- repartiría el mismo depósito dos veces.
CREATE TABLE IF NOT EXISTS vistos (
    belo_tx TEXT PRIMARY KEY,
    ts TEXT NOT NULL,
    que TEXT NOT NULL
);
"""


# ---------------------------------------------------------------- cantidades

def D(x) -> Decimal:
    """Cadena decimal -> Decimal. Nunca float."""
    return Decimal(str(x))


def fmt(d: Decimal, decimales: int) -> str:
    """Decimal -> cadena con los decimales de la moneda, truncando hacia abajo."""
    paso = Decimal(1).scaleb(-decimales)
    return str(d.quantize(paso, rounding=ROUND_DOWN))


def plata(d: Decimal, decimales: int) -> str:
    """Para leer: $1.200.000"""
    s = fmt(d, decimales)
    entero, _, dec = s.partition(".")
    neg = entero.startswith("-")
    entero = entero.lstrip("-")
    grupos = []
    while len(entero) > 3:
        grupos.insert(0, entero[-3:])
        entero = entero[:-3]
    grupos.insert(0, entero)
    out = "$" + ".".join(grupos) + ("," + dec if dec else "")
    return "-" + out if neg else out


# ---------------------------------------------------------------------- base

def conectar() -> sqlite3.Connection:
    BD.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(BD)
    con.row_factory = sqlite3.Row
    con.executescript(ESQUEMA)
    try:  # bases creadas antes de que existiera el token
        con.execute("ALTER TABLE personas ADD COLUMN token TEXT")
    except sqlite3.OperationalError:
        pass
    return con


def reglas() -> dict:
    return json.loads(REGLAS.read_text(encoding="utf-8"))


def poner(con, clave: str, valor: str) -> None:
    con.execute(
        "INSERT INTO estado (clave, valor) VALUES (?, ?) "
        "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
        (clave, valor),
    )
    con.commit()


def sacar(con, clave: str, defecto: str = "") -> str:
    fila = con.execute("SELECT valor FROM estado WHERE clave = ?", (clave,)).fetchone()
    return fila["valor"] if fila else defecto


def comprometido(con, moneda: str) -> Decimal:
    filas = con.execute(
        "SELECT comprometido FROM bolsillos WHERE moneda = ?", (moneda,)
    ).fetchall()
    return sum((D(f["comprometido"]) for f in filas), Decimal(0))


def saldo_libre(con, r: dict) -> Decimal:
    """Lo único que no se guarda: saldo real de Belo menos lo comprometido."""
    return D(sacar(con, "saldo_belo", "0")) - comprometido(con, r["moneda"])


# ------------------------------------------------------------ motor de reglas

class Rechazo(Exception):
    """Una regla no deja hacer esto. El mensaje es para el humano."""


def proponer_reparto(con, monto_str: str, r: dict) -> dict:
    """Dado lo que entró, repartirlo según las reglas.

    El residuo del redondeo va a 'libre': así la suma de los bolsillos es
    exactamente lo que entró, sin centavos perdidos.
    """
    monto = D(monto_str)
    if monto <= 0:
        raise Rechazo("El monto que entró tiene que ser mayor que cero.")

    dec = r["decimales"]
    pcts = sum(D(b["pct"]) for b in r["bolsillos"])
    if pcts > 100:
        raise Rechazo(
            f"Las reglas reparten {pcts}% y no puede pasar de 100%. Revisa reglas.json."
        )

    lineas, asignado = [], Decimal(0)
    for b in r["bolsillos"]:
        parte = D(fmt(monto * D(b["pct"]) / 100, dec))
        asignado += parte
        lineas.append({"bolsillo": b["nombre"], "monto": fmt(parte, dec),
                       "regla": f"{b['pct']}% a {b['nombre']}"})

    libre = monto - asignado
    lineas.append({"bolsillo": "libre", "monto": fmt(libre, dec),
                   "regla": r.get("libre", "el resto")})

    umbral = D(r["preguntar_sobre"])
    return {
        "monto": fmt(monto, dec),
        "moneda": r["moneda"],
        "lineas": lineas,
        "requiere_aprobacion": True,
        "sobre_umbral": monto > umbral,
        "explicacion": explicar(monto, lineas, r),
    }


def explicar(monto: Decimal, lineas: list, r: dict) -> str:
    """Una línea en español. Es el requisito de transparencia del reto."""
    dec = r["decimales"]
    partes = [f"{plata(D(l['monto']), dec)} a {l['bolsillo']}" for l in lineas
              if D(l["monto"]) > 0]
    cuerpo = ", ".join(partes[:-1]) + (" y " + partes[-1] if len(partes) > 1 else "")
    return f"Entraron {plata(monto, dec)}. Los repartí así: {cuerpo}."


def aplicar_reparto(con, propuesta: dict, r: dict) -> None:
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for l in propuesta["lineas"]:
        con.execute(
            "INSERT INTO bolsillos (nombre, moneda, comprometido) VALUES (?, ?, '0') "
            "ON CONFLICT(nombre) DO NOTHING",
            (l["bolsillo"], r["moneda"]),
        )
        fila = con.execute(
            "SELECT comprometido FROM bolsillos WHERE nombre = ?", (l["bolsillo"],)
        ).fetchone()
        nuevo = D(fila["comprometido"]) + D(l["monto"])
        con.execute("UPDATE bolsillos SET comprometido = ? WHERE nombre = ?",
                    (fmt(nuevo, r["decimales"]), l["bolsillo"]))
        con.execute(
            "INSERT INTO movimientos (ts, bolsillo, monto, motivo, regla) "
            "VALUES (?, ?, ?, ?, ?)",
            (ahora, l["bolsillo"], l["monto"], "reparto de un ingreso", l["regla"]),
        )
    con.commit()


def ya_visto(con, belo_tx: str) -> bool:
    return bool(con.execute("SELECT 1 FROM vistos WHERE belo_tx = ?",
                            (belo_tx,)).fetchone())


def marcar_visto(con, belo_tx: str, que: str) -> None:
    con.execute("INSERT OR IGNORE INTO vistos (belo_tx, ts, que) VALUES (?, ?, ?)",
                (belo_tx, datetime.now(timezone.utc).isoformat(timespec="seconds"), que))
    con.commit()


def guardar_belo(con, saldo: str, rendimiento: dict, r: dict) -> None:
    """Lo que el agente leyó del MCP de Belo. El contenedor no habla con Belo."""
    poner(con, "saldo_belo", fmt(D(saldo), r["decimales"]))
    poner(con, "leido_belo", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    for k in ("total", "hoy", "mes"):
        if k in rendimiento:
            poner(con, f"rendido_{k}", fmt(D(rendimiento[k]), r["decimales"]))


def registrar_deposito(con, belo_tx: str, monto: str, r: dict):
    """Un depósito de Belo deja una propuesta pendiente.

    Idempotente por el id del movimiento: el agente puede releer el historial
    cuantas veces quiera sin repartir dos veces la misma plata.
    """
    if not belo_tx:
        raise Rechazo("El depósito tiene que venir con su identificador de Belo.")
    if ya_visto(con, belo_tx):
        return None
    p = proponer_reparto(con, monto, r)
    p["belo_tx"] = belo_tx
    marcar_visto(con, belo_tx, f"depósito de {monto}")
    poner(con, "propuesta", json.dumps(p, ensure_ascii=False))
    return p


def pagado_este_mes(con, persona: str) -> Decimal:
    desde = datetime.now(timezone.utc).strftime("%Y-%m-01")
    filas = con.execute(
        "SELECT monto FROM movimientos WHERE persona = ? AND ts >= ?", (persona, desde)
    ).fetchall()
    return sum((abs(D(f["monto"])) for f in filas), Decimal(0))


def plan_pago(con, nombre: str, monto_str: str, r: dict) -> dict:
    """Comprobar un pago contra las reglas. No mueve plata: solo dice si se puede."""
    monto, dec = D(monto_str), r["decimales"]
    if monto <= 0:
        raise Rechazo("El monto a pagar tiene que ser mayor que cero.")

    p = con.execute("SELECT * FROM personas WHERE nombre = ?", (nombre,)).fetchone()
    if not p:
        raise Rechazo(f"No tengo a {nombre} en el equipo. Agrégala antes de pagarle.")
    if p["moneda"] != r["moneda"]:
        raise Rechazo(
            f"{nombre} cobra en {p['moneda']} y la nómina está en {r['moneda']}. "
            "Hay que convertir antes, y eso se aprueba aparte."
        )

    nomina = con.execute(
        "SELECT comprometido FROM bolsillos WHERE nombre = 'nómina'"
    ).fetchone()
    disponible = D(nomina["comprometido"]) if nomina else Decimal(0)
    if monto > disponible:
        raise Rechazo(
            f"En nómina hay {plata(disponible, dec)} y quieres pagar "
            f"{plata(monto, dec)}. No alcanza."
        )

    tope = D(r["tope_persona_mes"])
    ya = pagado_este_mes(con, nombre)
    if ya + monto > tope:
        raise Rechazo(
            f"A {nombre} ya le pagaste {plata(ya, dec)} este mes y el tope es "
            f"{plata(tope, dec)}. Este pago lo pasa por {plata(ya + monto - tope, dec)}."
        )

    return {
        "persona": nombre,
        "belotag": p["belotag"],
        "moneda": p["moneda"],
        "monto": fmt(monto, dec),
        "requiere_aprobacion": True,
        "sobre_umbral": monto > D(r["preguntar_sobre"]),
        "explicacion": (
            f"Pagarle {plata(monto, dec)} a {nombre} ({p['pais']}) por belotag "
            f"{p['belotag']}. Sale de nómina, que queda en "
            f"{plata(disponible - monto, dec)}."
        ),
    }


def registrar_pago(con, plan: dict, belo_tx: str, r: dict) -> None:
    """Después de que Belo confirmó. Descuenta el compromiso.

    Idempotente por el id de la transacción: un reintento no paga dos veces.
    """
    if belo_tx and ya_visto(con, belo_tx):
        raise Rechazo("Ese pago ya estaba registrado.")
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    fila = con.execute(
        "SELECT comprometido FROM bolsillos WHERE nombre = 'nómina'"
    ).fetchone()
    nuevo = D(fila["comprometido"]) - D(plan["monto"])
    con.execute("UPDATE bolsillos SET comprometido = ? WHERE nombre = 'nómina'",
                (fmt(nuevo, r["decimales"]), ))
    con.execute(
        "INSERT INTO movimientos (ts, bolsillo, monto, motivo, regla, persona, belo_tx)"
        " VALUES (?, 'nómina', ?, ?, ?, ?, ?)",
        (ahora, "-" + plan["monto"], f"pago a {plan['persona']}",
         "tope por persona", plan["persona"], belo_tx),
    )
    # el saldo real de Belo bajó otro tanto
    poner(con, "saldo_belo",
          fmt(D(sacar(con, "saldo_belo", "0")) - D(plan["monto"]), r["decimales"]))
    if belo_tx:
        marcar_visto(con, belo_tx, f"pago a {plan['persona']}")
    con.commit()


# -------------------------------------------------------------------- lectura

ESTADOS = {
    "planeado": "Pasó las reglas. Falta pedirle la cotización a Belo.",
    "cotizado": "Belo cotizó. Revisa el destino y el monto antes de confirmar.",
    "esperando": "Esperando que lo apruebes en la app de Belo.",
    "pagado": "Belo lo ejecutó.",
    "fallido": "Belo no lo ejecutó.",
}


def crear_pago(con, nombre: str, monto: str, r: dict) -> dict:
    """Planea un pago. Lo valida contra las reglas, pero no mueve nada."""
    plan = plan_pago(con, nombre, monto, r)
    if con.execute(
        "SELECT 1 FROM pagos WHERE persona = ? AND estado IN "
        "('planeado','cotizado','esperando')", (nombre,)
    ).fetchone():
        raise Rechazo(f"Ya hay un pago a {nombre} sin terminar. Ciérralo antes.")
    cur = con.execute(
        "INSERT INTO pagos (ts, persona, belotag, moneda, monto, estado) "
        "VALUES (?, ?, ?, ?, ?, 'planeado')",
        (datetime.now(timezone.utc).isoformat(timespec="seconds"), nombre,
         plan["belotag"], plan["moneda"], plan["monto"]))
    con.commit()
    return {**plan, "id": cur.lastrowid, "estado": "planeado"}


def pago(con, pago_id: int):
    f = con.execute("SELECT * FROM pagos WHERE id = ?", (pago_id,)).fetchone()
    if not f:
        raise Rechazo("No encuentro ese pago.")
    return f


def cotizar_pago(con, pago_id: int, comision: str, vence: str) -> None:
    """Lo que Belo cotizó. Una cotización no debita nada."""
    f = pago(con, pago_id)
    if f["estado"] not in ("planeado", "cotizado"):
        raise Rechazo(f"Ese pago ya está {f['estado']}; no se puede volver a cotizar.")
    con.execute("UPDATE pagos SET estado='cotizado', comision=?, vence=? WHERE id=?",
                (comision, vence, pago_id))
    con.commit()


def avanzar_pago(con, pago_id: int, estado: str, belo_tx: str, r: dict,
                 nota: str = "") -> None:
    """Mueve el pago por sus estados. Al llegar a 'pagado' toca el ledger."""
    if estado not in ("esperando", "pagado", "fallido"):
        raise Rechazo(f"No conozco el estado '{estado}'.")
    f = pago(con, pago_id)
    if f["estado"] == "pagado":
        raise Rechazo("Ese pago ya está cerrado.")
    if estado == "pagado":
        if f["estado"] == "planeado":
            raise Rechazo("Falta la cotización de Belo antes de darlo por pagado.")
        plan = {"persona": f["persona"], "monto": f["monto"]}
        registrar_pago(con, plan, belo_tx, r)
    con.execute("UPDATE pagos SET estado=?, belo_tx=?, nota=? WHERE id=?",
                (estado, belo_tx or f["belo_tx"], nota or f["nota"], pago_id))
    con.commit()


def pagos_abiertos(con, r: dict) -> list:
    dec = r["decimales"]
    return [
        {**dict(f), "legible": plata(D(f["monto"]), dec),
         "que_falta": ESTADOS.get(f["estado"], "")}
        for f in con.execute(
            "SELECT * FROM pagos WHERE estado != 'pagado' AND estado != 'fallido' "
            "ORDER BY id DESC")
    ]


def reglas_legibles(r: dict) -> dict:
    """Las reglas en palabras. El brief las pide claras, así que se ven."""
    dec = r["decimales"]
    return {
        "reparto": [f"{b['pct']}% a {b['nombre']}" for b in r["bolsillos"]]
                   + [f"{r.get('libre', 'el resto')}, a libre"],
        "limites": [
            f"A nadie más de {plata(D(r['tope_persona_mes']), dec)} al mes.",
            f"Por encima de {plata(D(r['preguntar_sobre']), dec)}, te pregunto siempre.",
            f"La reserva no baja de {plata(D(r['reserva_minima']), dec)}.",
            "Cada persona cobra en la moneda de su país; convertir se aprueba aparte.",
        ],
    }


def estado(con, r: dict) -> dict:
    dec = r["decimales"]
    bolsillos = [
        {"nombre": f["nombre"], "comprometido": f["comprometido"],
         "legible": plata(D(f["comprometido"]), dec)}
        for f in con.execute(
            "SELECT * FROM bolsillos WHERE moneda = ? ORDER BY rowid", (r["moneda"],))
    ]
    saldo = D(sacar(con, "saldo_belo", "0"))
    libre = saldo_libre(con, r)
    pend = sacar(con, "propuesta", "")
    return {
        "moneda": r["moneda"],
        "saldo_belo": fmt(saldo, dec),
        "saldo_belo_legible": plata(saldo, dec),
        "comprometido_legible": plata(comprometido(con, r["moneda"]), dec),
        "libre": fmt(libre, dec),
        "libre_legible": plata(libre, dec),
        "bolsillos": bolsillos,
        "propuesta": json.loads(pend) if pend else None,
        "reglas": reglas_legibles(r),
        "leido_belo": sacar(con, "leido_belo", ""),
        "rendido": {k: plata(D(sacar(con, f"rendido_{k}", "0")), dec)
                    for k in ("total", "hoy", "mes")},
        "pagos": pagos_abiertos(con, r),
        "personas": [
            {"nombre": f["nombre"], "pais": f["pais"], "belotag": f["belotag"],
             "moneda": f["moneda"], "enlace": f"/persona/{f['token']}"}
            for f in con.execute("SELECT * FROM personas")],
        "movimientos": [
            {**dict(f), "legible": plata(D(f["monto"]), dec)}
            for f in con.execute(
                "SELECT * FROM movimientos ORDER BY id DESC LIMIT 25")
        ],
    }


# ------------------------------------------------------------------------ cli

def main(argv: list) -> int:
    if not argv:
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    con, r = conectar(), reglas()

    if cmd == "init":
        for n, p, t, m in [("Ana", "Colombia", "ana", "COLt"),
                           ("Dani", "Colombia", "dani", "COLt"),
                           ("Caro", "Argentina", "caro", "ARGt"),
                           ("Luis", "México", "luis", "MEXt"),
                           ("Vale", "México", "vale", "MEXt")]:
            con.execute(
                "INSERT OR IGNORE INTO personas (nombre, pais, belotag, moneda, token)"
                " VALUES (?, ?, ?, ?, ?)",
                (n, p, t, m, secrets.token_urlsafe(12)))
        con.execute("UPDATE personas SET token = lower(hex(randomblob(9))) "
                    "WHERE token IS NULL OR token = ''")
        con.commit()
        print("Listo. Equipo cargado y bolsillos vacíos.")

    elif cmd == "ensayo":
        # Deja el ledger listo para ensayar la demo, sin tocar el equipo.
        for t in ("bolsillos", "movimientos", "vistos", "pagos"):
            con.execute(f"DELETE FROM {t}")
        con.execute("DELETE FROM estado")
        con.commit()
        monto = args[0] if args else "5000000"
        poner(con, "saldo_belo", fmt(D(monto), r["decimales"]))
        p = registrar_deposito(con, f"ensayo-{int(datetime.now().timestamp())}",
                               monto, r)
        print("Listo para ensayar.")
        print(p["explicacion"])
        print("\nAprueba en el panel: http://localhost:8099")

    elif cmd == "saldo":
        poner(con, "saldo_belo", fmt(D(args[0]), r["decimales"]))
        print(f"Saldo de Belo: {plata(D(args[0]), r['decimales'])}")

    elif cmd == "proponer":
        try:
            p = proponer_reparto(con, args[0], r)
        except Rechazo as e:
            print(f"No puedo: {e}")
            return 1
        poner(con, "propuesta", json.dumps(p, ensure_ascii=False))
        print(p["explicacion"])
        print("\nPendiente de tu aprobación.")

    elif cmd == "aprobar":
        pend = sacar(con, "propuesta", "")
        if not pend:
            print("No hay nada pendiente.")
            return 1
        p = json.loads(pend)
        aplicar_reparto(con, p, r)
        poner(con, "propuesta", "")
        print("Aprobado. " + p["explicacion"])

    elif cmd == "pagar":
        try:
            plan = plan_pago(con, args[0], args[1], r)
        except Rechazo as e:
            print(f"No puedo: {e}")
            return 1
        print(plan["explicacion"])
        print("\nFalta la cotización de Belo y tu confirmación en la app.")

    elif cmd == "registrar-pago":
        plan = plan_pago(con, args[0], args[1], r)
        registrar_pago(con, plan, args[2] if len(args) > 2 else "", r)
        print(f"Registrado. {plan['persona']} cobró {plata(D(plan['monto']), r['decimales'])}.")

    elif cmd == "pagos":
        for f in pagos_abiertos(con, r):
            print(f"#{f['id']}  {f['persona']:<8} {f['legible']:>14}  "
                  f"{f['estado']:<10} {f['que_falta']}")

    elif cmd == "estado":
        e = estado(con, r)
        print(f"Saldo en Belo   {e['saldo_belo_legible']}")
        print(f"Comprometido    {e['comprometido_legible']}")
        print(f"Libre           {e['libre_legible']}")
        for b in e["bolsillos"]:
            print(f"  {b['nombre']:<12} {b['legible']}")

    elif cmd == "servir":
        import panel
        con.close()
        panel.servir(r)

    else:
        print(f"No conozco '{cmd}'.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
