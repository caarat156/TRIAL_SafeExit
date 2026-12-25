"""Server FastAPI awal SafeExit untuk Fase 0 (belum memuat logika simulasi)."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# Lokasi root proyek dan folder frontend statis
PROJECT_ROOT: Path = Path(__file__).resolve().parents[3]
WEB_DIR: Path = PROJECT_ROOT / "web"


def create_app() -> FastAPI:
    """Membuat instance aplikasi FastAPI untuk antarmuka web lokal SafeExit."""
    application = FastAPI(
        title="SafeExit",
        description="Simulator evakuasi kebakaran berbasis AI (kerangka Fase 0).",
        version="0.1.0",
    )

    # Sajikan aset statis CSS/JS dari folder web/
    application.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

    @application.get("/")
    def index() -> FileResponse:
        """Mengembalikan halaman utama sementara (Fase 0)."""
        return FileResponse(WEB_DIR / "index.html")

    @application.get("/api/health")
    def health() -> dict[str, str]:
        """Endpoint pengecekan cepat bahwa server berjalan."""
        return {"status": "ok", "phase": "0"}

    return application


app: FastAPI = create_app()
