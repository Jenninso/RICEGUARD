"""Build the RiceGuard AI Android app (WebView wrapper) without Gradle.

Usage:
  python android\\build_apk.py                 build with the auto-detected laptop LAN IP
  python android\\build_apk.py --ip 192.168.1.58 [--port 8443]
  python android\\build_apk.py --install       build, then install to the USB-connected phone

Output: android\\build\\riceguard.apk (signed with certs\\riceguard-app.jks, created once).
The laptop address is embedded at build time; rebuild if the Wi-Fi IP changes.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scripts"))

BUILD = HERE / "build"
KEYSTORE = ROOT / "certs" / "riceguard-app.jks"
KEY_ALIAS = "riceguard"
KEY_PASS = "riceguard-dev"
PACKAGE = "com.riceguard.ai"
MIN_API = "24"


def fail(msg: str) -> None:
    print(f"ERROR: {msg}")
    sys.exit(1)


def find_sdk() -> Path:
    for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        v = os.environ.get(key, "").strip().strip('"')
        if v and Path(v).is_dir():
            return Path(v)
    local = os.environ.get("LOCALAPPDATA", "")
    if local and (Path(local) / "Android" / "Sdk").is_dir():
        return Path(local) / "Android" / "Sdk"
    fail("Android SDK not found. Set ANDROID_HOME.")
    raise SystemExit(1)


def newest(parent: Path, key=lambda p: p.name) -> Path:
    items = [p for p in parent.iterdir() if p.is_dir()] if parent.is_dir() else []
    if not items:
        fail(f"Nothing found in {parent}")
    stable = [p for p in items if "rc" not in p.name and "beta" not in p.name]
    items = stable or items

    def ver(p: Path):
        nums = []
        for part in key(p).replace("android-", "").replace("-", ".").split("."):
            nums.append(int(part) if part.isdigit() else 0)
        return nums

    return max(items, key=ver)


def run(args: list, **kw) -> str:
    args = [str(a) for a in args]
    proc = subprocess.run(args, capture_output=True, text=True, errors="replace", **kw)
    out = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        print(f"Command failed ({proc.returncode}): {' '.join(args)}")
        print(out)
        sys.exit(1)
    return out


def find_keytool() -> str:
    which = shutil.which("keytool")
    if which:
        return which
    java_home = os.environ.get("JAVA_HOME", "")
    if java_home and (Path(java_home) / "bin" / "keytool.exe").is_file():
        return str(Path(java_home) / "bin" / "keytool.exe")
    for base in (Path(r"C:\Program Files\Eclipse Adoptium"), Path(r"C:\Program Files\Java")):
        for p in sorted(base.glob("*/bin/keytool.exe"), reverse=True) if base.is_dir() else []:
            return str(p)
    fail("keytool not found (install a JDK).")
    return ""


def detect_ip() -> str:
    try:
        from scan_phone import detect_lan_ip
    except Exception as exc:  # pragma: no cover
        fail(f"Cannot import scripts/scan_phone.py: {exc}")
    found = detect_lan_ip()
    if not found:
        fail("Could not detect the laptop LAN IP. Pass --ip <address>.")
    return found[0]


def make_icons(res: Path) -> None:
    from PIL import Image

    src = ROOT / "frontend" / "assets" / "icon-512.png"
    if not src.is_file():
        fail(f"Icon source missing: {src}")
    img = Image.open(src).convert("RGBA")
    sizes = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
    for density, size in sizes.items():
        d = res / f"mipmap-{density}"
        d.mkdir(parents=True, exist_ok=True)
        img.resize((size, size), Image.LANCZOS).save(d / "ic_launcher.png")


def ensure_keystore() -> None:
    if KEYSTORE.is_file():
        return
    KEYSTORE.parent.mkdir(parents=True, exist_ok=True)
    print("Creating signing keystore certs\\riceguard-app.jks (one time)...")
    run([
        find_keytool(), "-genkeypair", "-keystore", KEYSTORE, "-alias", KEY_ALIAS,
        "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
        "-storepass", KEY_PASS, "-keypass", KEY_PASS, "-dname", "CN=RiceGuard",
    ])


def build(ip: str, port: int) -> Path:
    sdk = find_sdk()
    bt = newest(sdk / "build-tools")
    platform = newest(sdk / "platforms", key=lambda p: p.name)
    android_jar = platform / "android.jar"
    aapt2, zipalign = bt / "aapt2.exe", bt / "zipalign.exe"
    d8, apksigner = bt / "d8.bat", bt / "apksigner.bat"
    for tool in (aapt2, zipalign, d8, apksigner, android_jar):
        if not tool.is_file():
            fail(f"Missing SDK component: {tool}")
    javac = shutil.which("javac")
    if not javac:
        fail("javac not found (install a JDK and put it on PATH).")
    print(f"build-tools {bt.name}, {platform.name}")

    if BUILD.exists():
        shutil.rmtree(BUILD)
    classes, gen, compiled, dexout, srcdir = (BUILD / n for n in ("classes", "gen", "compiled", "dex", "src"))
    for d in (classes, gen, compiled, dexout, srcdir):
        d.mkdir(parents=True)

    base_url = f"https://{ip}:{port}/login.php"
    print(f"App URL: {base_url}")

    # Resources (copy to build dir, add generated icons)
    res = BUILD / "res"
    shutil.copytree(HERE / "res", res)
    make_icons(res)

    # Source with embedded URL
    pkg_dir = srcdir / "com" / "riceguard" / "ai"
    pkg_dir.mkdir(parents=True)
    template = (HERE / "MainActivity.java.template").read_text(encoding="utf-8")
    (pkg_dir / "MainActivity.java").write_text(template.replace("@@BASE_URL@@", base_url), encoding="utf-8")

    # aapt2 compile + link
    run([aapt2, "compile", "--dir", res, "-o", compiled])
    flats = sorted(str(p) for p in compiled.glob("*.flat"))
    unsigned = BUILD / "unsigned.apk"
    run([
        aapt2, "link", "-I", android_jar, "--manifest", HERE / "AndroidManifest.xml",
        "--min-sdk-version", MIN_API, "--target-sdk-version", "35",
        "--version-code", "1", "--version-name", "1.0",
        "-o", unsigned, "--java", gen, *flats,
    ])

    # javac
    sources = [str(p) for p in gen.rglob("*.java")] + [str(p) for p in srcdir.rglob("*.java")]
    run([javac, "-source", "8", "-target", "8", "-Xlint:-options", "-classpath", android_jar,
         "-d", classes, *sources])

    # d8
    class_files = [str(p) for p in classes.rglob("*.class")]
    run([d8, "--lib", android_jar, "--min-api", MIN_API, "--output", dexout, *class_files])
    dex = dexout / "classes.dex"
    if not dex.is_file():
        fail("d8 did not produce classes.dex")

    # add dex to apk root
    with zipfile.ZipFile(unsigned, "a", zipfile.ZIP_DEFLATED) as z:
        z.write(dex, "classes.dex")

    aligned = BUILD / "aligned.apk"
    run([zipalign, "-p", "-f", "4", unsigned, aligned])

    ensure_keystore()
    final = BUILD / "riceguard.apk"
    run([
        apksigner, "sign", "--ks", KEYSTORE, "--ks-key-alias", KEY_ALIAS,
        "--ks-pass", f"pass:{KEY_PASS}", "--key-pass", f"pass:{KEY_PASS}", "--out", final, aligned,
    ])
    run([apksigner, "verify", final])
    for tmp in (unsigned, aligned):
        tmp.unlink(missing_ok=True)
    return final


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the RiceGuard AI Android app.")
    parser.add_argument("--ip", help="Laptop LAN IP to embed (default: auto-detect)")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--install", action="store_true", help="Install on the USB-connected phone after building")
    args = parser.parse_args()

    ip = args.ip or detect_ip()
    apk = build(ip, args.port)
    print(f"\nAPK built: {apk}")
    if args.install:
        import install_app_to_phone

        return install_app_to_phone.main([])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
