"""Entry point untuk menjalankan server web lokal SafeExit dan membuka browser."""

import argparse
import sys
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

# Tambahkan folder src/ ke sys.path agar paket safeexit bisa diimpor langsung
PROJECT_ROOT: Path = Path(__file__).resolve().parent
SRC_DIR: Path = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def parse_args() -> argparse.Namespace:
    """Membaca argumen baris perintah untuk host, port, dan pembukaan browser."""
    parser = argparse.ArgumentParser(description="Jalankan server web lokal SafeExit.")
    parser.add_argument("--host", default="127.0.0.1", help="Alamat host lokal.")
    parser.add_argument("--port", type=int, default=8000, help="Port server lokal.")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Jangan membuka browser secara otomatis.",
    )
    return parser.parse_args()


def open_browser_later(url: str, delay_seconds: float = 0.8) -> None:
    """Membuka browser setelah server memiliki waktu singkat untuk siap menerima koneksi."""

    def _open() -> None:
        time.sleep(delay_seconds)
        webbrowser.open(url)

    thread = threading.Thread(target=_open, daemon=True)
    thread.start()


def main() -> None:
    """Menjalankan server FastAPI menggunakan uvicorn."""
    args = parse_args()
    url = f"http://{args.host}:{args.port}"
    print(f"SafeExit (Fase 0) berjalan di {url}")

    if not args.no_browser:
        open_browser_later(url)

    uvicorn.run("safeexit.server.app:app", host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
