"""Tes asap (smoke test) untuk memverifikasi kerangka proyek Fase 0."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from safeexit.server.app import app

PROJECT_ROOT: Path = Path(__file__).resolve().parents[1]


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


def test_fire_points_placeholder_valid_json() -> None:
    """Memastikan file data/scenarios/fire_points.json valid dan siap diisi Fase 1."""
    fire_points_path = PROJECT_ROOT / "data" / "scenarios" / "fire_points.json"
    assert fire_points_path.exists()

    data = json.loads(fire_points_path.read_text(encoding="utf-8"))
    assert data["target_count"] == 10
    assert isinstance(data["points"], list)
