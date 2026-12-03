"""Open the RiceGuard page on a USB-connected Android phone.

The laptop cannot install the PWA by itself. This script only detects an
authorized phone with adb and opens the app URL so the user can tap Install
(or Add to Home screen) on the phone.

Exit codes:
  0  opened the URL on every authorized phone
  1  adb is missing or could not be run
  2  no phone detected
  3  phone is unauthorized or offline (nothing opened)
  4  a phone was authorized but the browser did not open
  5  no LAN IPv4 address (and no --url was given)
  6  bad command-line arguments
"""

from __future__ import annotations

import argparse
import locale
import os
import shutil
import subprocess
import sys

# --- config (edit these if the site is not on port 80 at this path) ---
ADB_PATH = ""  # full path to adb.exe, or leave empty to auto-detect
# HTTPS server started by start_https.bat. Chrome only installs the app and allows the camera over HTTPS.
DEFAULT_PORT = 8443
DEFAULT_PATH = "/login.php"
PLATFORM_TOOLS_URL = "https://developer.android.com/tools/releases/platform-tools"

EXIT_OK = 0
EXIT_ADB = 1
EXIT_NO_DEVICE = 2
EXIT_NOT_READY = 3
EXIT_OPEN_FAILED = 4
EXIT_NO_IP = 5
EXIT_USAGE = 6

VIRTUAL_ADAPTER_HINTS = (
    "vethernet",
    "vmware",
    "virtualbox",
    "vbox",
    "hyper-v",
    "wsl",
    "loopback",
    "bluetooth",
    "docker",
    "virtual",
    "tunnel",
    "tap-",
    "npcap",
    "wan miniport",
    "default switch",
)


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def decode_output(data: bytes | None) -> str:
    if not data:
        return ""
    encodings = []
    preferred = locale.getpreferredencoding(False)
    if preferred:
        encodings.append(preferred)
    encodings.extend(["utf-8", "cp437"])
    for encoding in encodings:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def run_command(args: list[str], timeout: int = 40) -> tuple[int, str]:
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    except OSError as exc:
        return 127, str(exc)
    text = decode_output(completed.stdout) + decode_output(completed.stderr)
    return completed.returncode, text


def find_adb() -> str | None:
    candidates: list[str] = []
    if ADB_PATH.strip():
        candidates.append(ADB_PATH.strip())
    for key in ("RICEGUARD_ADB", "ADB_PATH"):
        value = os.environ.get(key, "").strip().strip('"')
        if value:
            candidates.append(value)
    which = shutil.which("adb")
    if which:
        candidates.append(which)

    local_app = os.environ.get("LOCALAPPDATA", "")
    user_profile = os.environ.get("USERPROFILE", "")
    sdk_roots = [
        os.environ.get("ANDROID_HOME", ""),
        os.environ.get("ANDROID_SDK_ROOT", ""),
        os.path.join(local_app, "Android", "Sdk") if local_app else "",
        os.path.join(user_profile, "AppData", "Local", "Android", "Sdk") if user_profile else "",
    ]
    for root in sdk_roots:
        root = root.strip().strip('"')
        if root:
            candidates.append(os.path.join(root, "platform-tools", "adb.exe"))
    candidates.extend(
        [
            r"C:\platform-tools\adb.exe",
            r"C:\Android\platform-tools\adb.exe",
            r"C:\adb\adb.exe",
        ]
    )

    seen: set[str] = set()
    for candidate in candidates:
        normalized = os.path.normcase(os.path.normpath(candidate))
        if not candidate or normalized in seen:
            continue
        seen.add(normalized)
        if os.path.isfile(candidate):
            return candidate
    return None


def print_adb_missing() -> None:
    print("adb was not found on this laptop.")
    print()
    print("Install Android SDK Platform-Tools, then either:")
    print("  - add the folder that contains adb.exe to PATH, or")
    print("  - set the RICEGUARD_ADB environment variable to the full path of adb.exe, or")
    print("  - set ADB_PATH at the top of scripts/scan_phone.py")
    print()
    print("Official download:")
    print(f"  {PLATFORM_TOOLS_URL}")


def parse_devices(text: str) -> list[dict[str, object]]:
    devices: list[dict[str, object]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("*") or line.lower().startswith("list of devices"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial = parts[0]
        state = parts[1]
        rest = parts[2:]
        if state == "no" and rest and rest[0] == "permissions":
            state = "no permissions"
            rest = rest[1:]
        extra: dict[str, str] = {}
        for token in rest:
            if ":" in token:
                key, value = token.split(":", 1)
                extra[key] = value
        devices.append({"serial": serial, "state": state, "extra": extra})
    return devices


def is_ipv4(value: str) -> bool:
    parts = value.split(".")
    if len(parts) != 4:
        return False
    try:
        return all(0 <= int(part) <= 255 for part in parts)
    except ValueError:
        return False


def is_private_ipv4(value: str) -> bool:
    if not is_ipv4(value):
        return False
    octets = [int(part) for part in value.split(".")]
    if octets[0] == 10:
        return True
    if octets[0] == 192 and octets[1] == 168:
        return True
    if octets[0] == 172 and 16 <= octets[1] <= 31:
        return True
    return False


def private_rank(value: str) -> int:
    octets = [int(part) for part in value.split(".")]
    if octets[0] == 192 and octets[1] == 168:
        return 0
    if octets[0] == 10:
        return 1
    return 2


def is_virtual_adapter(name: str) -> bool:
    lowered = name.lower()
    return any(hint in lowered for hint in VIRTUAL_ADAPTER_HINTS)


def parse_ipconfig(text: str) -> list[dict[str, object]]:
    adapters: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    for raw in text.splitlines():
        line = raw.rstrip()
        stripped = line.strip()
        if not stripped:
            continue
        if (
            current is not None
            and line[:1].isspace()
            and ":" not in stripped
            and is_ipv4(stripped.split("%")[0])
        ):
            gateways = current["gateways"]
            assert isinstance(gateways, list)
            gateways.append(stripped.split("%")[0])
            continue
        if line.endswith(":") and not line[:1].isspace() and "adapter" in line.lower():
            current = {"name": line[:-1].strip(), "ipv4": [], "gateways": []}
            adapters.append(current)
            continue
        if current is None or ":" not in line:
            continue
        label, value = line.split(":", 1)
        value = value.strip().split("(")[0].strip()
        label_lower = label.lower()
        if "ipv4 address" in label_lower or label_lower.strip().startswith("ip address"):
            ip = value.split("%")[0]
            if is_ipv4(ip):
                addresses = current["ipv4"]
                assert isinstance(addresses, list)
                addresses.append(ip)
        elif "default gateway" in label_lower and value:
            gateway = value.split("%")[0]
            if is_ipv4(gateway):
                gateways = current["gateways"]
                assert isinstance(gateways, list)
                gateways.append(gateway)
    return adapters


def pick_lan_ip(adapters: list[dict[str, object]]) -> tuple[str, str] | None:
    """Prefer a private IPv4 on a physical adapter that has a gateway."""
    ranked: list[tuple[int, int, str, str]] = []
    for adapter in adapters:
        name = str(adapter["name"])
        if is_virtual_adapter(name):
            continue
        addresses = adapter["ipv4"]
        gateways = adapter["gateways"]
        if not isinstance(addresses, list) or not isinstance(gateways, list):
            continue
        has_gateway = any(is_ipv4(str(gateway)) for gateway in gateways)
        for address in addresses:
            ip = str(address)
            if not is_private_ipv4(ip) or ip.startswith("127."):
                continue
            ranked.append((0 if has_gateway else 1, private_rank(ip), ip, name))
    if not ranked:
        return None
    ranked.sort()
    _gateway_rank, _private, ip, name = ranked[0]
    return ip, name


def detect_lan_ip() -> tuple[str, str] | None:
    code, text = run_command(["ipconfig"], timeout=20)
    if code != 0 and "IPv4" not in text:
        return None
    return pick_lan_ip(parse_ipconfig(text))


def build_url(ip: str, port: int, path: str, scheme: str = "https") -> str:
    if not path.startswith("/"):
        path = "/" + path
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        return f"{scheme}://{ip}{path}"
    return f"{scheme}://{ip}:{port}{path}"


def print_phone_setup() -> None:
    print("No Android phone detected.")
    print()
    print("Do this on the phone:")
    print("  1. Settings > About phone > tap Build number 7 times (Developer options).")
    print("  2. Settings > Developer options > turn on USB debugging.")
    print("  3. Connect the phone to this laptop with a USB cable.")
    print("  4. Tap Allow on the USB debugging / RSA prompt.")
    print()
    print("Wi-Fi only is not detected unless wireless debugging is already paired (Android 11+).")


def print_not_ready(unauthorized: list[dict[str, object]], offline: list[dict[str, object]]) -> None:
    if unauthorized:
        print("Phone found, but USB debugging is NOT authorized yet:")
        for device in unauthorized:
            print(f"  serial: {device['serial']}")
        print("On the phone, tap Allow on the \"Allow USB debugging?\" prompt.")
        print("Then run scan_phone.bat again.")
        print()
    if offline:
        print("Phone found, but it is OFFLINE:")
        for device in offline:
            print(f"  serial: {device['serial']}")
        print("Unplug the USB cable, plug it back in, and run scan_phone.bat again.")
        print()


def print_install_steps() -> None:
    print()
    print("Next step on the phone (sa phone):")
    print("  Chrome (or the browser that opened) should show RiceGuard.")
    print("  Tap the menu (three dots), then tap Install app or Add to Home screen.")
    print("  You must tap this on the phone. The laptop cannot install the app by itself.")
    print()
    print("This is the HTTPS link, so Chrome offers Install app and the camera works.")
    print("If the page shows a 'Not secure' / certificate warning, the phone still needs the")
    print("local certificate once: run  python scripts\\https_setup.py --push  then install")
    print("certs\\riceguard-ca.crt from Downloads (Settings > Security > Install a certificate > CA).")
    print("Also make sure start_https.bat is running on the laptop.")


def model_name(adb: str, serial: str, extra: dict[str, str]) -> str:
    code, text = run_command([adb, "-s", serial, "shell", "getprop", "ro.product.model"], timeout=20)
    model = text.strip().splitlines()[-1].strip() if text.strip() else ""
    if code == 0 and model and "error" not in model.lower():
        return model
    fallback = extra.get("model", "").replace("_", " ").strip()
    return fallback or "unknown model"


def open_url(adb: str, serial: str, url: str) -> tuple[bool, str]:
    # One shell string so characters like & in a custom URL are not split.
    safe_url = url.replace("'", "")
    shell_cmd = f"am start -a android.intent.action.VIEW -d '{safe_url}'"
    code, text = run_command([adb, "-s", serial, "shell", shell_cmd], timeout=30)
    lowered = text.lower()
    if code != 0 or "error:" in lowered or "exception" in lowered or "unable to resolve" in lowered:
        return False, text.strip() or f"adb exited {code}"
    return True, text.strip()


def resolve_url(args: argparse.Namespace) -> tuple[str | None, int]:
    given = args.url or args.url_pos
    if args.url and args.url_pos and args.url != args.url_pos:
        print("Pass only one URL (either --url or a single argument).")
        return None, EXIT_USAGE
    if given:
        if not (given.startswith("http://") or given.startswith("https://")):
            print("The URL must start with http:// or https://")
            print(f"Got: {given}")
            return None, EXIT_USAGE
        print(f"App URL: {given}")
        print("  (from the command line)")
        return given, EXIT_OK
    if args.port < 1 or args.port > 65535:
        print("Port must be between 1 and 65535.")
        return None, EXIT_USAGE
    found = detect_lan_ip()
    if found is None:
        print("Could not find a private LAN IPv4 address (192.168.x.x, 10.x.x.x, or 172.16-31.x.x).")
        print("Connect this laptop to Wi-Fi, or run:")
        print("  scan_phone.bat --url http://YOUR-LAN-IP/MACHINELEARNING/frontend/login.php")
        return None, EXIT_NO_IP
    ip, adapter = found
    url = build_url(ip, args.port, args.path)
    print(f"App URL: {url}")
    print(f"  (LAN IPv4 {ip} on {adapter})")
    return url, EXIT_OK


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        print(f"error: {message}")
        raise SystemExit(EXIT_USAGE)


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(
        description="Detect a USB Android phone and open RiceGuard in its browser."
    )
    parser.add_argument("url_pos", nargs="?", help="Full URL to open on the phone")
    parser.add_argument("--url", help="Full URL to open on the phone")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="HTTP port used to build the URL")
    parser.add_argument("--path", default=DEFAULT_PATH, help="URL path used to build the URL")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    args = build_parser().parse_args(argv)

    print("RiceGuard: open the app on a connected Android phone")
    print()

    adb = find_adb()
    if not adb:
        print_adb_missing()
        return EXIT_ADB
    print(f"adb: {adb}")

    code, version_text = run_command([adb, "version"], timeout=20)
    if code != 0:
        print("adb was found but did not run.")
        if version_text.strip():
            print(version_text.strip())
        print_adb_missing()
        return EXIT_ADB
    first_line = version_text.strip().splitlines()[0] if version_text.strip() else "adb"
    print(first_line)
    print()

    url, url_code = resolve_url(args)
    if url is None:
        return url_code
    print()

    code, devices_text = run_command([adb, "devices", "-l"], timeout=40)
    if code != 0:
        print("Could not list Android devices.")
        if devices_text.strip():
            print(devices_text.strip())
        return EXIT_ADB

    devices = parse_devices(devices_text)
    authorized = [device for device in devices if device["state"] == "device"]
    unauthorized = [device for device in devices if device["state"] == "unauthorized"]
    offline = [device for device in devices if device["state"] == "offline"]
    other = [
        device
        for device in devices
        if device["state"] not in {"device", "unauthorized", "offline"}
    ]

    if not devices:
        print_phone_setup()
        return EXIT_NO_DEVICE

    if unauthorized or offline:
        print_not_ready(unauthorized, offline)

    for device in other:
        print(f"Phone in state '{device['state']}' was skipped: {device['serial']}")
        print()

    if not authorized:
        print("No authorized phone yet, so the page was not opened.")
        return EXIT_NOT_READY

    failures = 0
    for device in authorized:
        serial = str(device["serial"])
        extra = device["extra"] if isinstance(device["extra"], dict) else {}
        model = model_name(adb, serial, extra)
        print(f"Authorized phone: {model}")
        print(f"  serial: {serial}")
        if serial.startswith("emulator-"):
            print("  This looks like an emulator, not a USB phone.")
        print("Opening the page in the phone browser...")
        ok, detail = open_url(adb, serial, url)
        if ok:
            print("  Browser start requested.")
            if detail:
                print(f"  {detail.splitlines()[-1]}")
        else:
            failures += 1
            print("  Could not open the browser on this phone.")
            if detail:
                print(f"  {detail}")
        print()

    if failures:
        print(f"Failed to open the page on {failures} phone(s).")
        return EXIT_OPEN_FAILED

    print_install_steps()
    return EXIT_OK


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print()
        print("Stopped.")
        sys.exit(EXIT_ADB)
