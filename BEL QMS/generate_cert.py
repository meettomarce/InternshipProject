"""
Offline TLS Certificate Generator for BEL QMS (Zero Internet Required).

Creates a local Root CA (`certs/bel-qms-root-ca.crt`) and a CA-signed server
certificate (`certs/cert.pem`, `certs/key.pem`) with proper Subject Alternative
Names (SAN) for localhost, the server hostname, and all local IPv4 addresses.

Uses OpenSSL (from PATH or Git for Windows). Never requires internet access.

Usage:
    python generate_cert.py
    python generate_cert.py --reset
    python generate_cert.py --hostname qms.bel.internal --ip 192.168.10.25
"""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CERTS_DIR = os.path.join(BASE_DIR, "certs")
CA_KEY_PATH = os.path.join(CERTS_DIR, "bel-qms-root-ca.key")
CA_CERT_PATH = os.path.join(CERTS_DIR, "bel-qms-root-ca.crt")
SERVER_KEY_PATH = os.path.join(CERTS_DIR, "key.pem")
SERVER_CERT_PATH = os.path.join(CERTS_DIR, "cert.pem")


def find_openssl() -> str:
    """Locate an offline OpenSSL binary on Windows or Linux/macOS."""
    found = shutil.which("openssl")
    if found:
        return found

    candidates = [
        r"C:\Program Files\Git\usr\bin\openssl.exe",
        r"C:\Program Files (x86)\Git\usr\bin\openssl.exe",
        r"C:\Program Files\OpenSSL-Win64\bin\openssl.exe",
        r"C:\OpenSSL-Win64\bin\openssl.exe",
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path

    raise RuntimeError(
        "OpenSSL executable not found. Install Git for Windows or OpenSSL, "
        "or place your IT-issued cert.pem and key.pem inside the 'certs/' folder."
    )


def detect_local_identities() -> tuple[list[str], list[str]]:
    """Return local DNS names and IPv4 addresses for certificate SAN entries."""
    dns_names = ["localhost"]
    ips = ["127.0.0.1"]

    hostname = socket.gethostname()
    if hostname and hostname not in dns_names:
        dns_names.append(hostname)
    try:
        fqdn = socket.getfqdn()
        if fqdn and fqdn not in dns_names:
            dns_names.append(fqdn)
    except OSError:
        pass

    try:
        for ip in socket.gethostbyname_ex(hostname)[2]:
            if ip and ip not in ips and ":" not in ip:
                ips.append(ip)
    except OSError:
        pass

    return dns_names, ips


def _run_openssl(openssl: str, args: list[str]) -> None:
    proc = subprocess.run(
        [openssl, *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"OpenSSL failed ({' '.join(args[:3])}):\n{proc.stderr.strip() or proc.stdout.strip()}"
        )


def generate_certs(
    extra_dns: list[str] | None = None,
    extra_ips: list[str] | None = None,
    reset: bool = False,
) -> tuple[str, str]:
    """Generate Root CA + SAN-enabled server certificate in `certs/`."""
    os.makedirs(CERTS_DIR, exist_ok=True)

    if not reset and os.path.isfile(SERVER_CERT_PATH) and os.path.isfile(SERVER_KEY_PATH):
        print(f"[INFO] Using existing TLS certificate: {SERVER_CERT_PATH}")
        return SERVER_CERT_PATH, SERVER_KEY_PATH

    openssl = find_openssl()
    dns_names, ips = detect_local_identities()
    for d in (extra_dns or []):
        d = d.strip()
        if d and d not in dns_names:
            dns_names.append(d)
    for ip in (extra_ips or []):
        ip = ip.strip()
        if ip and ip not in ips:
            ips.append(ip)

    print(f"[INFO] Using OpenSSL: {openssl}")
    print(f"[INFO] SAN DNS names: {', '.join(dns_names)}")
    print(f"[INFO] SAN IP addresses: {', '.join(ips)}")

    with tempfile.TemporaryDirectory() as tmp:
        # 1. Create local Root CA if missing or --reset
        if reset or not (os.path.isfile(CA_CERT_PATH) and os.path.isfile(CA_KEY_PATH)):
            ca_cnf = os.path.join(tmp, "ca.cnf")
            with open(ca_cnf, "w", encoding="utf-8") as fh:
                fh.write(
                    "[req]\n"
                    "distinguished_name = dn\n"
                    "x509_extensions = v3_ca\n"
                    "prompt = no\n\n"
                    "[dn]\n"
                    "C = IN\n"
                    "O = Bharat Electronics Limited\n"
                    "OU = Quality Management SBU\n"
                    "CN = BEL QMS Offline Local Root CA\n\n"
                    "[v3_ca]\n"
                    "subjectKeyIdentifier = hash\n"
                    "authorityKeyIdentifier = keyid:always,issuer\n"
                    "basicConstraints = critical, CA:true, pathlen:0\n"
                    "keyUsage = critical, keyCertSign, cRLSign\n"
                )
            _run_openssl(openssl, ["genrsa", "-out", CA_KEY_PATH, "2048"])
            _run_openssl(
                openssl,
                [
                    "req", "-x509", "-new", "-nodes",
                    "-key", CA_KEY_PATH,
                    "-sha256", "-days", "3650",
                    "-out", CA_CERT_PATH,
                    "-config", ca_cnf,
                ],
            )
            print(f"[OK] Generated local Root CA: {CA_CERT_PATH}")
        else:
            print(f"[INFO] Reusing existing local Root CA: {CA_CERT_PATH}")

        # 2. Generate Server Key & CSR
        server_csr = os.path.join(tmp, "server.csr")
        ext_cnf = os.path.join(tmp, "server_ext.cnf")
        req_cnf = os.path.join(tmp, "server_req.cnf")
        primary_cn = extra_dns[0] if extra_dns else (dns_names[1] if len(dns_names) > 1 else "localhost")

        with open(req_cnf, "w", encoding="utf-8") as fh:
            fh.write(
                "[req]\n"
                "distinguished_name = dn\n"
                "prompt = no\n\n"
                "[dn]\n"
                "C = IN\n"
                "O = Bharat Electronics Limited\n"
                "OU = Quality Management SBU\n"
                f"CN = {primary_cn}\n"
            )

        san_lines = [f"DNS.{i} = {name}" for i, name in enumerate(dns_names, start=1)]
        san_lines += [f"IP.{i} = {ip}" for i, ip in enumerate(ips, start=1)]

        with open(ext_cnf, "w", encoding="utf-8") as fh:
            fh.write(
                "authorityKeyIdentifier = keyid,issuer\n"
                "basicConstraints = critical, CA:false\n"
                "keyUsage = critical, digitalSignature, keyEncipherment\n"
                "extendedKeyUsage = serverAuth\n"
                "subjectAltName = @alt_names\n\n"
                "[alt_names]\n"
                + "\n".join(san_lines) + "\n"
            )

        _run_openssl(openssl, ["genrsa", "-out", SERVER_KEY_PATH, "2048"])
        _run_openssl(
            openssl,
            [
                "req", "-new",
                "-key", SERVER_KEY_PATH,
                "-out", server_csr,
                "-config", req_cnf,
            ],
        )

        # 3. Sign Server Certificate with Local Root CA (397 days for Chrome/Edge compliance)
        serial_file = os.path.join(tmp, "ca.srl")
        _run_openssl(
            openssl,
            [
                "x509", "-req",
                "-in", server_csr,
                "-CA", CA_CERT_PATH,
                "-CAkey", CA_KEY_PATH,
                "-CAcreateserial",
                "-CAserial", serial_file,
                "-out", SERVER_CERT_PATH,
                "-days", "397",
                "-sha256",
                "-extfile", ext_cnf,
            ],
        )

    print(f"[OK] Generated TLS server cert: {SERVER_CERT_PATH}")
    print(f"[OK] Generated TLS server key : {SERVER_KEY_PATH}")
    print(f"[TIP] To remove browser warnings on LAN PCs, trust ONLY: {CA_CERT_PATH}")
    print("      NEVER copy or share 'key.pem' or 'bel-qms-root-ca.key'.")
    return SERVER_CERT_PATH, SERVER_KEY_PATH


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate offline TLS certificates for BEL QMS.")
    parser.add_argument("--reset", action="store_true", help="Regenerate Root CA and server certificate.")
    parser.add_argument("--hostname", action="append", default=[], help="Extra DNS hostname for SAN (repeatable).")
    parser.add_argument("--ip", action="append", default=[], help="Extra IPv4 address for SAN (repeatable).")
    args = parser.parse_args()
    try:
        generate_certs(extra_dns=args.hostname, extra_ips=args.ip, reset=args.reset)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
