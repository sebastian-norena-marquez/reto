#!/usr/bin/env python3
"""Panel del dueño. Servidor de la librería estándar: nada que instalar.

Sirve panel.html y un puñado de endpoints JSON sobre el ledger de reparto.py.
No tiene login a propósito: corre en local y es de un solo dueño.
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import reparto as R

RAIZ = Path(__file__).parent
PUERTO = int(os.environ.get("PUERTO", "8099"))
# En local escucha solo en loopback. El contenedor pone HOST=0.0.0.0 porque la
# publicación de Docker ya está limitada a 127.0.0.1 en compose.yaml.
HOST = os.environ.get("HOST", "127.0.0.1")
ORIGENES = {None, f"http://localhost:{PUERTO}", f"http://127.0.0.1:{PUERTO}"}
# Host esperado: sin esto, un dominio que resuelva a 127.0.0.1 podría leer el
# estado desde el navegador del dueño y llevarse los enlaces privados del equipo.
ANFITRIONES = {f"localhost:{PUERTO}", f"127.0.0.1:{PUERTO}", f"[::1]:{PUERTO}"}


class Mango(BaseHTTPRequestHandler):
    reglas = None

    # Una conexión por petición: el servidor es multihilo y SQLite no deja
    # compartir una conexión entre hilos. Sobre un archivo local cuesta nada.
    @property
    def con(self):
        if not hasattr(self, "_con"):
            self._con = R.conectar()
        return self._con

    def finish(self):
        super().finish()
        if hasattr(self, "_con"):
            self._con.close()

    def responder(self, cuerpo: bytes, tipo: str, codigo: int = 200) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def json(self, dato, codigo: int = 200) -> None:
        self.responder(json.dumps(dato, ensure_ascii=False).encode(),
                       "application/json; charset=utf-8", codigo)

    def anfitrion_ajeno(self) -> bool:
        return (self.headers.get("Host") or "") not in ANFITRIONES

    def do_GET(self):
        if self.anfitrion_ajeno():
            return self.json({"error": "Petición de otro sitio."}, 403)
        if self.path in ("/", "/index.html"):
            self.responder((RAIZ / "panel.html").read_bytes(),
                           "text/html; charset=utf-8")
        elif self.path == "/api/estado":
            self.json(R.estado(self.con, self.reglas))
        elif self.path.startswith("/persona/"):
            # Enlace privado de alguien del equipo: sin registro y sin login, pero
            # por un token que no se adivina — el nombre sí se adivina.
            ruta, _, consulta = self.path.partition("?")
            if consulta == "json":
                self.json(self.resumen_persona(ruta.split("/persona/", 1)[1]))
            else:
                self.responder((RAIZ / "persona.html").read_bytes(),
                               "text/html; charset=utf-8")
        else:
            self.json({"error": "No hay nada en esa dirección."}, 404)

    def do_POST(self):
        if self.anfitrion_ajeno():
            return self.json({"error": "Petición de otro sitio."}, 403)
        # El panel no tiene login: corre en local y es de un solo dueño. Pero sin
        # esto, cualquier página que el dueño abra podría aprobar un reparto desde
        # su propio navegador. Exigir JSON obliga a un preflight que no contestamos.
        tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip()
        if tipo != "application/json" or self.headers.get("Origin") not in ORIGENES:
            return self.json({"error": "Petición de otro sitio."}, 403)
        largo = int(self.headers.get("Content-Length") or 0)
        cuerpo = json.loads(self.rfile.read(largo) or b"{}")
        try:
            if self.path == "/api/saldo":
                R.poner(self.con, "saldo_belo",
                        R.fmt(R.D(cuerpo["monto"]), self.reglas["decimales"]))
            elif self.path == "/api/belo":
                # lo que el agente leyó del MCP: saldo y rendimiento acumulado
                R.guardar_belo(self.con, cuerpo["saldo"],
                               cuerpo.get("rendimiento", {}), self.reglas)
            elif self.path == "/api/deposito":
                p = R.registrar_deposito(self.con, cuerpo.get("belo_tx", ""),
                                         cuerpo["monto"], self.reglas)
                if p is None:
                    return self.json({"nuevo": False,
                                      "estado": R.estado(self.con, self.reglas)})
            elif self.path == "/api/registrar-pago":
                # la idempotencia va antes de las reglas: si no, un reintento se
                # rechaza por el tope mensual y el motivo que damos es el falso
                tx = cuerpo.get("belo_tx", "")
                if tx and R.ya_visto(self.con, tx):
                    raise R.Rechazo("Ese pago ya estaba registrado.")
                plan = R.plan_pago(self.con, cuerpo["persona"], cuerpo["monto"],
                                   self.reglas)
                R.registrar_pago(self.con, plan, tx, self.reglas)
            elif self.path == "/api/proponer":
                p = R.proponer_reparto(self.con, cuerpo["monto"], self.reglas)
                R.poner(self.con, "propuesta", json.dumps(p, ensure_ascii=False))
            elif self.path == "/api/aprobar":
                pend = R.sacar(self.con, "propuesta", "")
                if not pend:
                    raise R.Rechazo("No hay ninguna propuesta pendiente.")
                R.aplicar_reparto(self.con, json.loads(pend), self.reglas)
                R.poner(self.con, "propuesta", "")
            elif self.path == "/api/descartar":
                R.poner(self.con, "propuesta", "")
            elif self.path == "/api/pagar":
                plan = R.crear_pago(self.con, cuerpo["persona"], cuerpo["monto"],
                                    self.reglas)
                return self.json({"plan": plan,
                                  "estado": R.estado(self.con, self.reglas)})
            elif self.path == "/api/pago-cotizado":
                # lo que Belo cotizó: no debita nada todavía
                R.cotizar_pago(self.con, int(cuerpo["id"]), cuerpo["comision"],
                               cuerpo["vence"])
            elif self.path == "/api/pago-estado":
                R.avanzar_pago(self.con, int(cuerpo["id"]), cuerpo["estado"],
                               cuerpo.get("belo_tx", ""), self.reglas,
                               cuerpo.get("nota", ""))
            else:
                return self.json({"error": "No hay nada en esa dirección."}, 404)
        except R.Rechazo as e:
            return self.json({"error": str(e)}, 400)
        except (KeyError, ValueError, ArithmeticError) as e:
            return self.json({"error": f"No entendí el dato: {e}"}, 400)
        self.json(R.estado(self.con, self.reglas))

    def resumen_persona(self, token: str) -> dict:
        p = self.con.execute("SELECT * FROM personas WHERE token = ?",
                             (token,)).fetchone()
        if not p:
            return {"error": "No encontré a esa persona."}
        dec = self.reglas["decimales"]
        movs = self.con.execute(
            "SELECT * FROM movimientos WHERE persona = ? ORDER BY id DESC",
            (p["nombre"],)).fetchall()
        cobrado = sum((abs(R.D(m["monto"])) for m in movs), R.D(0))
        return {
            "nombre": p["nombre"], "pais": p["pais"], "belotag": p["belotag"],
            "moneda": p["moneda"], "cobrado_legible": R.plata(cobrado, dec),
            "movimientos": [{"ts": m["ts"], "motivo": m["motivo"],
                             "legible": R.plata(R.D(m["monto"]), dec)} for m in movs],
        }

    def log_message(self, *a):  # el servidor de la stdlib habla demasiado
        pass


def servir(reglas) -> None:
    Mango.reglas = reglas
    with ThreadingHTTPServer((HOST, PUERTO), Mango) as s:
        print(f"Reparto en http://localhost:{PUERTO} (escuchando en {HOST})")
        s.serve_forever()


if __name__ == "__main__":
    servir(R.reglas())
