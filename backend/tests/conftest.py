"""Fixtures comunes: reloj fijo en la mañana del 28/11/2026 (la del brief)."""

from __future__ import annotations

from datetime import datetime

import pytest

from kairo.infrastructure.reloj import ZONA_COLOMBIA, RelojFijo

AHORA = datetime(2026, 11, 28, 10, 0, tzinfo=ZONA_COLOMBIA)


@pytest.fixture
def reloj() -> RelojFijo:
    return RelojFijo(AHORA)
