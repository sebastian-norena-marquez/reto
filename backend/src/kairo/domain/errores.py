"""Errores del dominio."""


class ErrorDominio(Exception):
    """Error de negocio. El mensaje es para la persona, en español."""

    def __init__(self, mensaje: str, accion: str | None = None) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.accion = accion


class MontoInvalido(ErrorDominio):
    """Un monto no se pudo leer como decimal exacto."""


class TransicionInvalida(ErrorDominio):
    """Una propuesta no puede pasar al estado pedido desde el estado actual."""


class ReglaInvalida(ErrorDominio):
    """Los parámetros de una regla no son válidos para su tipo."""


class DatoInvalido(ErrorDominio):
    """Un dato de entrada no cumple las reglas del dominio."""
