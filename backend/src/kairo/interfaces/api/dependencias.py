"""Acceso al contenedor desde los routers."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from kairo.composicion import Contenedor


def obtener_contenedor(request: Request) -> Contenedor:
    return request.app.state.contenedor


ContenedorDep = Annotated[Contenedor, Depends(obtener_contenedor)]
