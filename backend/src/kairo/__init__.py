"""Kairo: tesorería multimoneda para empresas, conectada a una cuenta Belo."""


def main() -> None:
    """Arranca la API con uvicorn (comando `kairo`)."""
    import os

    import uvicorn

    uvicorn.run(
        "kairo.interfaces.api.app:app",
        host=os.environ.get("KAIRO_HOST", "127.0.0.1"),
        port=int(os.environ.get("KAIRO_PORT", "8000")),
    )
