"""Relojes: el del sistema (hora de Colombia) y uno fijo para pruebas y demos."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

#: Colombia no tiene horario de verano: UTC−5 todo el año.
ZONA_COLOMBIA = timezone(timedelta(hours=-5), "COT")


class RelojSistema:
    def ahora(self) -> datetime:
        return datetime.now(ZONA_COLOMBIA)

    def hoy(self) -> date:
        return self.ahora().date()


class RelojFijo:
    """Reloj que solo avanza cuando se le pide."""

    def __init__(self, instante: datetime) -> None:
        if instante.tzinfo is None:
            instante = instante.replace(tzinfo=ZONA_COLOMBIA)
        self.instante = instante

    def ahora(self) -> datetime:
        return self.instante

    def hoy(self) -> date:
        return self.instante.astimezone(ZONA_COLOMBIA).date()

    def avanzar(self, **delta: float) -> None:
        self.instante += timedelta(**delta)
