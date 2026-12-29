"""Tes asap (smoke test) untuk memverifikasi kerangka proyek Fase 0."""

from fastapi.testclient import TestClient

from safeexit.server.app import app


def test_health_endpoint() -> None:
    """Memastikan endpoint /api/health merespons status ok pada Fase 0."""
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "phase": "0"}


def test_index_page_served() -> None:
    """Memastikan halaman utama HTML dapat dibuka lewat FastAPI."""
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert "SafeExit" in response.text
