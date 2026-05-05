import shutil
import socket
import sys
from pathlib import Path
import uvicorn


def clear_pycache():
    for pycache in Path(__file__).resolve().parent.rglob("__pycache__"):
        try:
            shutil.rmtree(pycache, ignore_errors=True)
        except Exception:
            pass


def find_available_host(port: int = 8000):
    for candidate in ["0.0.0.0", "127.0.0.1"]:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((candidate, port))
            sock.close()
            return candidate
        except OSError:
            sock.close()
    return None


def run():
    clear_pycache()

    port = 8000
    host = find_available_host(port)

    if host is None:
        print(f"[ERROR] Cannot bind to port {port}. Close other programs using it.")
        sys.exit(1)

    print(f"[INFO] Server: http://{host}:{port}")
    if host == "127.0.0.1":
        print("[INFO] (0.0.0.0 was occupied, localhost only)")

    uvicorn.run("backend.main:app", host=host, port=port)


if __name__ == "__main__":
    run()
