#!/usr/bin/env python3
"""Chequeo del ledger y el motor de reglas.  python3 test_reparto.py

Lo que de verdad importa aquí: que la suma de los bolsillos sea exactamente lo
que entró (ni un peso perdido en el redondeo) y que ninguna regla se pueda
saltar. Si algo de eso se rompe, el producto miente sobre plata ajena.
"""

import tempfile
from decimal import Decimal
from pathlib import Path

import reparto as R

R.BD = Path(tempfile.mkdtemp()) / "prueba.db"
REGLAS = R.reglas()


def limpio():
    if R.BD.exists():
        R.BD.unlink()
    con = R.conectar()
    con.execute("INSERT OR IGNORE INTO personas VALUES ('Ana','Colombia','ana','COLt','tok-ana')")
    con.execute("INSERT OR IGNORE INTO personas VALUES ('Caro','Argentina','caro','ARGt','tok-caro')")
    con.commit()
    return con


def suma(p):
    return sum(R.D(l["monto"]) for l in p["lineas"])


# --- el reparto no pierde ni un peso ---------------------------------------

con = limpio()
p = R.proponer_reparto(con, "5000000", REGLAS)
reparto = {l["bolsillo"]: l["monto"] for l in p["lineas"]}
assert reparto["nómina"] == "2400000", reparto
assert reparto["impuestos"] == "950000", reparto
assert reparto["reserva"] == "1000000", reparto
assert reparto["libre"] == "650000", reparto
assert suma(p) == Decimal("5000000"), suma(p)

# un monto feo: el residuo del redondeo cae en libre, no se evapora
for monto in ["1", "7", "1000001", "333333", "99999999"]:
    p = R.proponer_reparto(con, monto, REGLAS)
    assert suma(p) == R.D(monto), (monto, str(suma(p)))

# --- lo que las reglas no dejan pasar --------------------------------------

for malo in ["0", "-5000"]:
    try:
        R.proponer_reparto(con, malo, REGLAS)
        raise AssertionError(f"aceptó un monto de {malo}")
    except R.Rechazo:
        pass

try:
    R.proponer_reparto(con, "1000", {**REGLAS, "bolsillos": [
        {"nombre": "a", "pct": "80"}, {"nombre": "b", "pct": "30"}]})
    raise AssertionError("aceptó repartir 110%")
except R.Rechazo:
    pass

# --- el saldo libre es una resta, no un dato guardado ----------------------

con = limpio()
R.poner(con, "saldo_belo", "5000000")
assert R.saldo_libre(con, REGLAS) == Decimal("5000000")

p = R.proponer_reparto(con, "5000000", REGLAS)
R.aplicar_reparto(con, p, REGLAS)
assert R.comprometido(con, "COLt") == Decimal("5000000")
assert R.saldo_libre(con, REGLAS) == Decimal(0), "todo quedó con dueño"

# --- pagar: cada regla cierra su puerta ------------------------------------

try:
    R.plan_pago(con, "Quien Sea", "1000", REGLAS)
    raise AssertionError("pagó a alguien que no está en el equipo")
except R.Rechazo:
    pass

try:
    R.plan_pago(con, "Caro", "1000", REGLAS)
    raise AssertionError("pagó en ARGt desde una nómina en COLt")
except R.Rechazo:
    pass

try:
    R.plan_pago(con, "Ana", "3000000", REGLAS)   # en nómina solo hay 2.400.000
    raise AssertionError("pagó más de lo que hay en nómina")
except R.Rechazo:
    pass

plan = R.plan_pago(con, "Ana", "1200000", REGLAS)
assert plan["belotag"] == "ana"
assert plan["sobre_umbral"] is True, "1.200.000 pasa el umbral de 500.000"

# --- el pago descuenta el compromiso y el saldo real -----------------------

R.registrar_pago(con, plan, "tx-123", REGLAS)
nomina = con.execute(
    "SELECT comprometido FROM bolsillos WHERE nombre='nómina'").fetchone()
assert nomina["comprometido"] == "1200000", nomina["comprometido"]
assert R.D(R.sacar(con, "saldo_belo")) == Decimal("3800000")
assert R.saldo_libre(con, REGLAS) == Decimal(0), "sigue sin haber plata sin dueño"

# --- el tope mensual cuenta lo ya pagado -----------------------------------

try:
    R.plan_pago(con, "Ana", "1000000", REGLAS)   # 1,2M + 1M pasa el tope de 2M
    raise AssertionError("se saltó el tope mensual")
except R.Rechazo as e:
    assert "tope" in str(e)

# --- el mismo depósito no se reparte dos veces -----------------------------

con = limpio()
R.poner(con, "saldo_belo", "1000000")
p1 = R.registrar_deposito(con, "tx-dep-1", "1000000", REGLAS)
assert p1 is not None and p1["belo_tx"] == "tx-dep-1"
assert R.registrar_deposito(con, "tx-dep-1", "1000000", REGLAS) is None, \
    "releyó el historial y repartió el mismo depósito otra vez"
# otro depósito sí entra
assert R.registrar_deposito(con, "tx-dep-2", "500000", REGLAS) is not None

try:
    R.registrar_deposito(con, "", "1000", REGLAS)
    raise AssertionError("aceptó un depósito sin identificador de Belo")
except R.Rechazo:
    pass

# --- el mismo pago no se registra dos veces --------------------------------

con = limpio()
R.poner(con, "saldo_belo", "5000000")
R.aplicar_reparto(con, R.proponer_reparto(con, "5000000", REGLAS), REGLAS)
plan = R.plan_pago(con, "Ana", "1000000", REGLAS)
R.registrar_pago(con, plan, "tx-pago-1", REGLAS)
try:
    R.registrar_pago(con, plan, "tx-pago-1", REGLAS)
    raise AssertionError("registró el mismo pago dos veces")
except R.Rechazo:
    pass
assert R.D(R.sacar(con, "saldo_belo")) == Decimal("4000000"), "solo bajó una vez"

# --- el pago recorre sus estados, y no se salta ninguno --------------------

con = limpio()
R.poner(con, "saldo_belo", "5000000")
R.aplicar_reparto(con, R.proponer_reparto(con, "5000000", REGLAS), REGLAS)

pg = R.crear_pago(con, "Ana", "1200000", REGLAS)
assert pg["estado"] == "planeado"

try:
    R.crear_pago(con, "Ana", "100000", REGLAS)
    raise AssertionError("dejó abrir dos pagos a la misma persona")
except R.Rechazo:
    pass

# no se puede dar por pagado sin que Belo haya cotizado
try:
    R.avanzar_pago(con, pg["id"], "pagado", "tx-x", REGLAS)
    raise AssertionError("lo dio por pagado sin cotización")
except R.Rechazo:
    pass

R.cotizar_pago(con, pg["id"], "0", "2026-11-29T12:00:00Z")
assert R.pago(con, pg["id"])["estado"] == "cotizado"
R.avanzar_pago(con, pg["id"], "esperando", "", REGLAS)
R.avanzar_pago(con, pg["id"], "pagado", "tx-real-1", REGLAS)

f = R.pago(con, pg["id"])
assert f["estado"] == "pagado" and f["belo_tx"] == "tx-real-1"
nom = con.execute("SELECT comprometido FROM bolsillos WHERE nombre='nómina'").fetchone()
assert nom["comprometido"] == "1200000", nom["comprometido"]
assert R.D(R.sacar(con, "saldo_belo")) == Decimal("3800000")
assert R.pagos_abiertos(con, REGLAS) == [], "un pago cerrado no sigue abierto"

# un pago cerrado no se reabre
try:
    R.avanzar_pago(con, pg["id"], "pagado", "tx-real-1", REGLAS)
    raise AssertionError("reabrió un pago cerrado")
except R.Rechazo:
    pass

# un estado que no existe
try:
    R.avanzar_pago(con, pg["id"], "inventado", "", REGLAS)
    raise AssertionError("aceptó un estado inventado")
except R.Rechazo:
    pass

# --- el rendimiento que leyó el agente -------------------------------------

R.guardar_belo(con, "4000000", {"total": "12345", "hoy": "300", "mes": "9000"}, REGLAS)
e = R.estado(con, REGLAS)
assert e["rendido"]["total"] == "$12.345", e["rendido"]
assert e["personas"][0]["enlace"].startswith("/persona/"), e["personas"][0]

# --- formato para leer ------------------------------------------------------

assert R.plata(Decimal("1200000"), 0) == "$1.200.000"
assert R.plata(Decimal("-650000"), 0) == "-$650.000"
assert R.plata(Decimal("1234.56"), 2) == "$1.234,56"

print("todo bien")
