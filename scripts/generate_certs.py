"""
Generates self-signed Root CA and server certificates for Mosquitto TLS (port 8883).
"""

import datetime
import ipaddress
import os
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def generate_certificates(certs_dir: Path):
    certs_dir.mkdir(parents=True, exist_ok=True)

    ca_key_path = certs_dir / "ca.key"
    ca_crt_path = certs_dir / "ca.crt"
    server_key_path = certs_dir / "server.key"
    server_crt_path = certs_dir / "server.crt"

    print(f"[*] Generating CA and Server certificates in: {certs_dir}...")

    # 1. Generate CA Private Key & Certificate
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ca_subject = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "Ignis Root CA"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Ignis Control"),
    ])
    now = datetime.datetime.now(datetime.timezone.utc)
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_subject)
        .issuer_name(ca_subject)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(ca_key, hashes.SHA256())
    )

    with open(ca_key_path, "wb") as f:
        f.write(
            ca_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.TraditionalOpenSSL,
                serialization.NoEncryption(),
            )
        )

    with open(ca_crt_path, "wb") as f:
        f.write(ca_cert.public_bytes(serialization.Encoding.PEM))

    # 2. Generate Server Private Key & Certificate
    server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    server_subject = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "mqtt"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Ignis Control"),
    ])
    san = x509.SubjectAlternativeName([
        x509.DNSName("mqtt"),
        x509.DNSName("localhost"),
        x509.DNSName("ignis_mqtt"),
        x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
    ])
    server_cert = (
        x509.CertificateBuilder()
        .subject_name(server_subject)
        .issuer_name(ca_subject)
        .public_key(server_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=3650))
        .add_extension(san, critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(ca_key, hashes.SHA256())
    )

    with open(server_key_path, "wb") as f:
        f.write(
            server_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.TraditionalOpenSSL,
                serialization.NoEncryption(),
            )
        )

    with open(server_crt_path, "wb") as f:
        f.write(server_cert.public_bytes(serialization.Encoding.PEM))

    print(f"[+] Saved CA certificate to: {ca_crt_path}")
    print(f"[+] Saved Server certificate to: {server_crt_path}")
    print("[+] All TLS certificates generated successfully.")


if __name__ == "__main__":
    certs_path = Path(__file__).resolve().parent.parent / "mosquitto" / "config" / "certs"
    generate_certificates(certs_path)

