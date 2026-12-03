"""Find a phone plugged into this computer and open RiceGuard on it.

The QR image and the USB scan only answer requests that come from this PC,
so another device on the network cannot list or drive the phone.
"""

from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import cv2
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["install"])

_SERIAL = re.compile(r"^[A-Za-z0-9:._-]{1,80}$")


class OpenOnPhone(BaseModel):
    serial: str
    url: str


def lan_ipv4_addresses() -> list[str]:
    found: list[str] = []

    def add(ip: str) -> None:
        if ip and not ip.startswith("127.") and ip not in found:
            found.append(ip)

    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 80))
        add(probe.getsockname()[0])
        probe.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            add(info[4][0])
    except OSError:
        pass
    return found


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else ""


def _from_this_computer(request: Request) -> bool:
    host = _client_ip(request)
    if host in {"127.0.0.1", "::1", "localhost"} or host.startswith("::ffff:127.0.0.1"):
        return True
    return host in lan_ipv4_addresses()


def _require_this_computer(request: Request) -> None:
    if not _from_this_computer(request):
        raise HTTPException(status_code=403, detail="Open this page on the computer, not from another device.")


def phone_url(url: str) -> str:
    """Keep a link that points at this computer, and rewrite localhost to the Wi-Fi address."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Use the link shown on this computer.")
    if parsed.username or parsed.password:
        raise HTTPException(status_code=400, detail="Invalid link.")
    path = parsed.path or "/install.php"
    if not path.startswith("/") or ".." in path:
        raise HTTPException(status_code=400, detail="Invalid link.")
    host = parsed.hostname
    allowed = set(lan_ipv4_addresses()) | {"127.0.0.1", "localhost"}
    if host not in allowed:
        raise HTTPException(status_code=400, detail="That address is not this computer.")
    if host in {"127.0.0.1", "localhost"}:
        ips = lan_ipv4_addresses()
        if not ips:
            raise HTTPException(
                status_code=400,
                detail="This computer has no Wi-Fi address. Join the same Wi-Fi as the phone.",
            )
        host = ips[0]
    port = f":{parsed.port}" if parsed.port else ""
    query = f"?{parsed.query}" if parsed.query else ""
    return f"{parsed.scheme}://{host}{port}{path}{query}"


def find_adb() -> str | None:
    found = shutil.which("adb")
    if found:
        return found
    roots = [
        os.environ.get("ANDROID_HOME", ""),
        os.environ.get("ANDROID_SDK_ROOT", ""),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk"),
    ]
    for root in roots:
        if not root:
            continue
        candidate = Path(root) / "platform-tools" / "adb.exe"
        if candidate.is_file():
            return str(candidate)
    return None


def adb_devices(adb: str) -> list[dict]:
    try:
        result = subprocess.run([adb, "devices"], capture_output=True, text=True, timeout=8)
    except (OSError, subprocess.TimeoutExpired):
        return []
    devices = []
    for line in result.stdout.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] in {"device", "unauthorized", "offline"}:
            devices.append({"serial": parts[0], "state": parts[1]})
    return devices


def usb_phone_names() -> list[str]:
    script = (
        "Get-PnpDevice -PresentOnly | "
        "Where-Object { $_.FriendlyName -match "
        "'Android|iPhone|iPad|Samsung|Galaxy|Pixel|Redmi|OPPO|vivo|Huawei|Xiaomi|ADB Interface|MTP' } | "
        "ForEach-Object { $_.FriendlyName }"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            timeout=12,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    names = []
    for line in result.stdout.splitlines():
        name = line.strip()
        if name and name not in names:
            names.append(name)
    return names[:12]


def qr_png(url: str) -> bytes:
    matrix = cv2.QRCodeEncoder_create().encode(url)
    if matrix is None or matrix.size == 0:
        raise HTTPException(status_code=500, detail="Could not draw the QR code.")
    quiet = cv2.copyMakeBorder(matrix, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
    image = cv2.resize(quiet, (quiet.shape[1] * 10, quiet.shape[0] * 10), interpolation=cv2.INTER_NEAREST)
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise HTTPException(status_code=500, detail="Could not draw the QR code.")
    return encoded.tobytes()


@router.get("/install/status")
def install_status(request: Request):
    _require_this_computer(request)
    ips = lan_ipv4_addresses()
    adb = find_adb()
    return {
        "ip": ips[0] if ips else "",
        "ips": ips,
        "adb": bool(adb),
        "devices": adb_devices(adb) if adb else [],
        "usb_phones": usb_phone_names(),
    }


@router.get("/install/qr")
def install_qr(url: str, request: Request):
    _require_this_computer(request)
    target = phone_url(url)
    return Response(qr_png(target), media_type="image/png", headers={"Cache-Control": "no-store"})


@router.post("/install/open")
def install_open(body: OpenOnPhone, request: Request):
    _require_this_computer(request)
    if not _SERIAL.fullmatch(body.serial):
        raise HTTPException(status_code=400, detail="Unknown phone.")
    adb = find_adb()
    if not adb:
        raise HTTPException(status_code=400, detail="adb is not installed on this computer. Scan the QR code instead.")
    target = phone_url(body.url)
    ready = [item for item in adb_devices(adb) if item["serial"] == body.serial and item["state"] == "device"]
    if not ready:
        raise HTTPException(status_code=400, detail="That phone is not ready. Allow USB debugging, then scan again.")
    try:
        result = subprocess.run(
            [adb, "-s", body.serial, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", target],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HTTPException(status_code=502, detail="Could not open the phone.") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "Could not open the phone.").strip()
        raise HTTPException(status_code=502, detail=detail[:300])
    return {"ok": True, "url": target}
