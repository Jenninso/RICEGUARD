"""Install the RiceGuard AI Android app on a USB-connected phone with adb.

Usage:
  python scripts/install_app_to_phone.py            install android\\build\\riceguard.apk (build first if missing)
  python scripts/install_app_to_phone.py --build    always rebuild first
  python scripts/install_app_to_phone.py --serial XXXX --launch
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APK = ROOT / "android" / "build" / "riceguard.apk"
PACKAGE = "com.riceguard.ai"

sys.path.insert(0, str(Path(__file__).resolve().parent))

from scan_phone import find_adb, parse_devices, print_adb_missing, run_command  # noqa: E402

INSTALL_HINTS = {
    "INSTALL_FAILED_UPDATE_INCOMPATIBLE": "A copy signed with another key is installed. Run: adb uninstall com.riceguard.ai, then retry.",
    "INSTALL_FAILED_USER_RESTRICTED": "The phone blocked the USB install. Enable 'Install via USB' / 'USB debugging (Security settings)' in Developer options, and accept the prompt on the phone screen.",
    "INSTALL_FAILED_INSUFFICIENT_STORAGE": "Not enough free storage on the phone.",
    "INSTALL_FAILED_OLDER_SDK": "The phone's Android version is older than 7.0 (API 24).",
    "INSTALL_FAILED_VERIFICATION_FAILURE": "Play Protect / package verifier rejected the app. Allow it on the phone and retry.",
    "INSTALL_FAILED_ABORTED": "The install was cancelled on the phone. Accept the install prompt and retry.",
    "INSTALL_FAILED_ALREADY_EXISTS": "Already installed (use -r, which this script does).",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install RiceGuard AI on a USB-connected Android phone.")
    parser.add_argument("--serial", help="Use this device serial")
    parser.add_argument("--build", action="store_true", help="Rebuild the APK first")
    parser.add_argument("--launch", action="store_true", help="Launch the app after installing")
    args = parser.parse_args(argv)

    if args.build or not APK.is_file():
        print("Building the APK first...")
        code = subprocess.call([sys.executable, str(ROOT / "android" / "build_apk.py")])
        if code != 0 or not APK.is_file():
            print("Build failed.")
            return 1

    adb = find_adb()
    if not adb:
        print_adb_missing()
        return 1
    run_command([adb, "start-server"], timeout=30)
    _, text = run_command([adb, "devices", "-l"], timeout=30)
    devices = parse_devices(text)

    if not devices:
        print("No phone detected. Connect it with a USB cable, unlock it, and enable USB debugging.")
        return 2
    ready = [d for d in devices if d["state"] == "device" and (not args.serial or d["serial"] == args.serial)]
    if not ready:
        for d in devices:
            if d["state"] == "unauthorized":
                print(f"Phone {d['serial']} is UNAUTHORIZED: unlock it and tap 'Allow' on the 'Allow USB debugging?' prompt "
                      "(tick 'Always allow'), then run this again.")
            elif d["state"] == "offline":
                print(f"Phone {d['serial']} is OFFLINE: unplug/replug the cable or toggle USB debugging.")
            else:
                print(f"Phone {d['serial']} state: {d['state']}")
        return 2

    dev = ready[0]
    serial = str(dev["serial"])
    model = dev["extra"].get("model", "") if isinstance(dev["extra"], dict) else ""
    print(f"Installing on {serial} {model} ...")
    code, out = run_command([adb, "-s", serial, "install", "-r", str(APK)], timeout=180)
    print(out.strip())
    if code != 0 or "Success" not in out:
        match = re.search(r"INSTALL_[A-Z_]+|INSTALL_FAILED_[A-Z_]+", out)
        if match:
            print(f"\nInstall failed: {match.group(0)}")
            print(INSTALL_HINTS.get(match.group(0), "See the adb message above."))
        else:
            print("\nInstall failed. Check the phone screen for a USB install prompt and try again.")
        return 1

    print("\nRiceGuard AI is installed on the phone.")
    if args.launch:
        run_command([adb, "-s", serial, "shell", "monkey", "-p", PACKAGE, "-c",
                     "android.intent.category.LAUNCHER", "1"], timeout=30)
        print("Launched.")
    else:
        print("Open 'RiceGuard AI' from the phone's app list.")
    print("If the page shows a certificate error, install certs/riceguard-ca.crt on the phone once "
          "(Settings > Security > Encryption & credentials > Install a certificate > CA certificate).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
