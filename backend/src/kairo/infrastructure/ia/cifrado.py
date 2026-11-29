"""Cifrado simétrico local (Fernet) para la API key guardada en la base.

La clave sale de `KAIRO_SECRETO` (cualquier texto; se deriva con SHA-256) o, si no está, de un archivo
local (`.kairo-secreto`, permisos 0600, ignorado por git) que se crea la primera vez.
"""

from __future__ import annotations

import base64
import hashlib
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from kairo.application.errores import Conflicto


def _clave_de_texto(secreto: str) -> bytes:
    return base64.urlsafe_b64encode(hashlib.sha256(secreto.encode("utf-8")).digest())


def clave_local(secreto: str | None, archivo: Path) -> bytes:
    """Clave Fernet desde el secreto dado o desde el archivo (lo crea con 0600 si no existe)."""
    if secreto:
        return _clave_de_texto(secreto)
    if archivo.exists():
        return archivo.read_bytes().strip()
    clave = Fernet.generate_key()
    archivo.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(archivo, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as f:
        f.write(clave)
    return clave


class CifradorFernet:
    """Implementación de `Cifrador`."""

    def __init__(self, clave: bytes) -> None:
        self._fernet = Fernet(clave)

    def cifrar(self, texto: str) -> str:
        return self._fernet.encrypt(texto.encode("utf-8")).decode("ascii")

    def descifrar(self, cifrado: str) -> str:
        try:
            return self._fernet.decrypt(cifrado.encode("ascii")).decode("utf-8")
        except InvalidToken as error:
            raise Conflicto(
                "No pudimos leer la API key guardada (cambió la clave local).",
                accion="Vuelve a conectar tu IA en Ajustes.",
            ) from error
