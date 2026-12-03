"""
RiceGuard AI desktop launcher.

Starts the FastAPI server (which also serves the web UI), waits until it is
healthy, then opens the app in the default browser.
"""
from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PID_FILE = ROOT / "app" / "riceguard.pid"
LOG_FILE = ROOT / "api.log"


def _load_port() -> int:
    port = 8010
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key.strip().upper() == "PORT":
                try:
                    port = int(value.strip())
                except ValueError:
                    pass
                break
    return port


def _port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _health_ok(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as resp:
            return resp.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def _read_pid() -> int | None:
    if not PID_FILE.exists():
        return None
    try:
        return int(PID_FILE.read_text(encoding="utf-8").strip())
    except ValueError:
        return None


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _write_pid(pid: int) -> None:
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(pid), encoding="utf-8")


def _clear_pid() -> None:
    if PID_FILE.exists():
        PID_FILE.unlink()


def start(open_browser: bool = True) -> int:
    os.chdir(ROOT)
    port = _load_port()
    url = f"http://127.0.0.1:{port}/"

    if _health_ok(port):
        print(f"RiceGuard AI is already running at {url}")
        if open_browser:
            webbrowser.open(url)
        return 0

    if _port_in_use(port):
        print(f"ERROR: port {port} is in use but /api/health did not respond.")
        print("Close the other program using that port, then try again.")
        return 1

    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS

    with LOG_FILE.open("w", encoding="utf-8") as log:
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.main:app",
                "--host",
                "0.0.0.0",
                "--port",
                str(port),
            ],
            cwd=str(ROOT),
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=creationflags,
            close_fds=True,
        )

    _write_pid(proc.pid)
    print(f"Starting RiceGuard AI on {url} ...")

    for _ in range(45):
        if _health_ok(port):
            print("RiceGuard AI is ready.")
            print(f"App     : {url}")
            print(f"API docs: http://127.0.0.1:{port}/api/docs")
            print(f"Logs    : {LOG_FILE}")
            if open_browser:
                webbrowser.open(url)
            return 0
        if proc.poll() is not None:
            break
        time.sleep(1)

    print("ERROR: RiceGuard AI did not become healthy in time.")
    if LOG_FILE.exists():
        print("--- last log lines ---")
        lines = LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
        print("\n".join(lines[-40:]))
    return 1


def stop() -> int:
    port = _load_port()
    pid = _read_pid()
    stopped = False

    if pid and _pid_alive(pid):
        try:
            if sys.platform == "win32":
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    check=False,
                    capture_output=True,
                )
            else:
                os.kill(pid, 15)
            stopped = True
        except OSError as exc:
            print(f"Could not stop PID {pid}: {exc}")

    # Fallback: find listener on the app port (Windows).
    if sys.platform == "win32" and _port_in_use(port):
        try:
            out = subprocess.check_output(
                ["netstat", "-ano", "-p", "tcp"],
                text=True,
                errors="replace",
            )
            for line in out.splitlines():
                if f":{port} " in line and "LISTENING" in line:
                    parts = line.split()
                    listen_pid = parts[-1]
                    if listen_pid.isdigit():
                        subprocess.run(
                            ["taskkill", "/PID", listen_pid, "/T", "/F"],
                            check=False,
                            capture_output=True,
                        )
                        stopped = True
        except (subprocess.CalledProcessError, OSError):
            pass

    _clear_pid()
    if stopped or not _port_in_use(port):
        print("RiceGuard AI stopped.")
        return 0

    print("RiceGuard AI does not appear to be running.")
    return 0


def status() -> int:
    port = _load_port()
    if _health_ok(port):
        print(f"Running at http://127.0.0.1:{port}/")
        return 0
    print("Not running.")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="RiceGuard AI desktop launcher")
    parser.add_argument(
        "action",
        nargs="?",
        default="start",
        choices=["start", "stop", "status", "restart"],
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Start the server without opening a browser window",
    )
    args = parser.parse_args()

    if args.action == "start":
        return start(open_browser=not args.no_browser)
    if args.action == "stop":
        return stop()
    if args.action == "status":
        return status()
    if args.action == "restart":
        stop()
        time.sleep(1)
        return start(open_browser=not args.no_browser)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
