"""Servidor MCP de Kairo: cualquier IA que hable MCP (Claude, ChatGPT, Cursor…) se enlaza a Kairo.

Solo lectura y simulación. Transportes: stdio (`uv run kairo-mcp`) y streamable HTTP en `/mcp`.
"""

from kairo.interfaces.mcp.servidor import crear_servidor_mcp, main

__all__ = ["crear_servidor_mcp", "main"]
