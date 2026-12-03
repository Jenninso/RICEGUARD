"""Create a local HTTPS certificate for RiceGuard AI so an Android phone can install the app.

Chrome on Android only offers "Install app" and allows the camera on HTTPS pages, so the
phone must open the site over https://<laptop-LAN-IP>:8443.

What this script does:
  - certs/riceguard-ca.crt  Local certificate authority (created once, reused afterwards).
                            Install this file on the phone one time (see the printed steps).
  - certs/server.crt/.key   Server certificate for the laptop's current LAN IP (regenerated
                            every run, so it still matches when the Wi-Fi IP changes).

Usage:
  python scripts/https_setup.py            create / refresh the certificates
  python scripts/https_setup.py --push     also copy riceguard-ca.crt to the phone over ADB
"""

from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import subprocess
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).resolve().parent.parent
CERT_DIR = ROOT / "certs"
CA_CERT = CERT_DIR / "riceguard-ca.crt"
CA_KEY = CERT_DIR / "riceguard-ca.key"
SERVER_CERT = CERT_DIR / "server.crt"
SERVER_KEY = CERT_DIR / "server.key"
PHONE_DIR = "/sdcard/Download"

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _write_key(path: Path, key: rsa.RSAPrivateKey) -> None:
    path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )


def _load_or_create_ca() -> tuple[x509.Certificate, rsa.RSAPrivateKey]:
    if CA_CERT.exists() and CA_KEY.exists():
        cert = x509.load_pem_x509_certificate(CA_CERT.read_bytes())
        key = serialization.load_pem_private_key(CA_KEY.read_bytes(), password=None)
        if cert.not_valid_after_utc > _now() + dt.timedelta(days=30):
            return cert, key

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "RiceGuard AI Local CA")])
    now = _now()
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=5))
        .not_valid_after(now + dt.timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True, content_commitment=False, key_encipherment=False,
                data_encipherment=False, key_agreement=False, key_cert_sign=True,
                crl_sign=True, encipher_only=False, decipher_only=False,
            ),
            critical=True,
        )
        # Needed so OpenSSL/Android can match the server cert's Authority Key Identifier to this CA.
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .sign(key, hashes.SHA256())
    )
    CERT_DIR.mkdir(parents=True, exist_ok=True)
    CA_CERT.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    _write_key(CA_KEY, key)
    return cert, key


def _lan_ips() -> list[str]:
    try:
        from scan_phone import detect_lan_ip  # reuse the adapter logic from scan_phone.py
    except Exception:
        return []
    found = detect_lan_ip()
    return [found[0]] if found else []


def _create_server_cert(ca_cert: x509.Certificate, ca_key: rsa.RSAPrivateKey, ips: list[str]) -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    sans: list[x509.GeneralName] = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    for ip in ips:
        sans.append(x509.IPAddress(ipaddress.ip_address(ip)))
    name_text = ips[0] if ips else "localhost"
    now = _now()
    cert = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name_text)]))
        .issuer_name(ca_cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=5))
        .not_valid_after(now + dt.timedelta(days=365))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.SubjectAlternativeName(sans), critical=False)
        .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True, content_commitment=False, key_encipherment=True,
                data_encipherment=False, key_agreement=False, key_cert_sign=False,
                crl_sign=False, encipher_only=False, decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False
        )
        .sign(ca_key, hashes.SHA256())
    )
    SERVER_CERT.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    _write_key(SERVER_KEY, key)


def _push_to_phone() -> int:
    try:
        from scan_phone import find_adb, parse_devices, run_command
    except Exception as exc:  # pragma: no cover
        print(f"Cannot load scan_phone helpers: {exc}")
        return 1
    adb = find_adb()
    if not adb:
        print("adb not found. Copy certs/riceguard-ca.crt to the phone by hand (USB file transfer).")
        return 1
    _, out = run_command([adb, "devices", "-l"])
    devices = [d for d in parse_devices(out) if d.get("state") == "device"]
    if not devices:
        print("No authorized phone found. Connect the phone with USB debugging on, then run again.")
        return 2
    serial = str(devices[0]["serial"])
    code, out = run_command([adb, "-s", serial, "push", str(CA_CERT), f"{PHONE_DIR}/riceguard-ca.crt"])
    print(out.strip())
    return 0 if code == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--push", action="store_true", help="copy the CA certificate to the phone over ADB")
    args = parser.parse_args(argv)

    ips = _lan_ips()
    if not ips:
        print("Could not detect the laptop's Wi-Fi IP. Make sure the laptop is on the same Wi-Fi as the phone.")
        return 1

    ca_cert, ca_key = _load_or_create_ca()
    _create_server_cert(ca_cert, ca_key, ips)

    print("HTTPS certificates ready:")
    print(f"  CA (install on phone once):  {CA_CERT}")
    print(f"  Server cert for IP:          {', '.join(ips)}")
    print()
    print("Start the HTTPS server with start_https.bat, then open on the phone:")
    print(f"  https://{ips[0]}:8443/login.php")

    if args.push:
        return _push_to_phone()

    print()
    print("One-time phone setup (Android):")
    print("  1. Run:  python scripts/https_setup.py --push   (copies riceguard-ca.crt to Downloads)")
    print("  2. Phone: Settings > Security > Encryption & credentials > Install a certificate")
    print("     > CA certificate > Install anyway > pick riceguard-ca.crt from Downloads.")
    print("     (On some phones: Settings > Security & privacy > More security settings.)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
