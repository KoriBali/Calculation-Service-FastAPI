"""Smoke test of the FastAPI shell after the legacy modules were removed."""

import pytest


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


@pytest.mark.parametrize(
    "path",
    # /api/opening-part/calculate is back with the python_calc b6ca120 contract
    # (tests/api/test_api_opening_part.py).
    ["/api/section-check/calculate", "/api/load-object/calculate"],
)
def test_legacy_endpoints_are_gone(client, path):
    assert client.post(path, json={}).status_code == 404