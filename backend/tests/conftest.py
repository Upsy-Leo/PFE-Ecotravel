"""Réglage commun à tous les tests (lu automatiquement par pytest)."""

import pytest

from backend.adaptateurs import ors


@pytest.fixture(autouse=True)
def sans_limite_par_minute(monkeypatch):
    """Coupe la limite d'itinéraires par minute d'OpenRouteService pendant les tests.

    Les sources sont simulées : un test peut rejouer cent itinéraires en une seconde sans
    que cela soit une rafale. Le test de la limite elle-même la rallume (test_ors.py).
    """
    monkeypatch.setattr(ors, "LIMITE_ACTIVE", False)
