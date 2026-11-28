#!/usr/bin/env python3
"""
Ignis Control: MQTT Node and Backend Provisioning Utility

Provisions credentials in Mosquitto password file and configures topic-level ACLs.
- Node users: Restricted to publish ONLY to `ignis/nodes/<node_id>/telemetry` (cannot subscribe).
- Backend user: Restricted to subscribe ONLY to `ignis/nodes/+/telemetry`.

Usage:
    python scripts/provision_node.py --node-id node-2
    python scripts/provision_node.py --node-id node-3 --password custom_secret_123
    python scripts/provision_node.py --backend --password backend_secret_456
"""

import argparse
import base64
import hashlib
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path


def hash_mosquitto_password(password: str) -> str:
    """
    Computes Mosquitto 2.x standard PBKDF2-SHA512 password hash.
    Format: $7$101$<base64_salt>$<base64_hash>
    """
    salt = os.urandom(16)
    salt_b64 = base64.b64encode(salt).decode("ascii")
    derived = hashlib.pbkdf2_hmac(
        "sha512",
        password.encode("utf-8"),
        salt,
        iterations=101,
        dklen=64
    )
    hash_b64 = base64.b64encode(derived).decode("ascii")
    return f"$7$101${salt_b64}${hash_b64}"


def update_password_file(passwd_path: Path, username: str, password: str):
    """
    Adds or updates a username/password entry in the Mosquitto password file.
    Prefers mosquitto_passwd binary if installed; otherwise uses pure Python PBKDF2 hash.
    """
    passwd_path.parent.mkdir(parents=True, exist_ok=True)
    if not passwd_path.exists():
        passwd_path.touch()

    # If mosquitto_passwd CLI is available on system
    mosquitto_passwd_bin = shutil.which("mosquitto_passwd")
    if mosquitto_passwd_bin:
        try:
            subprocess.run(
                [mosquitto_passwd_bin, "-b", str(passwd_path), username, password],
                check=True,
                capture_output=True,
                text=True
            )
            return
        except Exception:
            pass  # Fallback to pure Python hashing

    # Fallback: Python PBKDF2-SHA512 hash
    lines = []
    if passwd_path.exists():
        with open(passwd_path, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]

    user_found = False
    new_hash = hash_mosquitto_password(password)
    updated_lines = []

    for line in lines:
        if line.startswith(f"{username}:"):
            updated_lines.append(f"{username}:{new_hash}")
            user_found = True
        else:
            updated_lines.append(line)

    if not user_found:
        updated_lines.append(f"{username}:{new_hash}")

    with open(passwd_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(updated_lines) + "\n")


def update_acl_file(acl_path: Path, username: str, topic_permission: str):
    """
    Appends or updates ACL entry for the given user.
    `topic_permission`: e.g. "write ignis/nodes/<node_id>/telemetry" or "read ignis/nodes/+/telemetry"
    """
    acl_path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    if acl_path.exists():
        with open(acl_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

    # Parse sections to remove existing user block if present
    filtered_lines = []
    skip = False
    for line in lines:
        stripped = line.strip()
        if stripped == f"user {username}":
            skip = True
            continue
        if skip and stripped.startswith("user "):
            skip = False
        if not skip:
            filtered_lines.append(line)

    # Append new clean block
    new_block = [
        f"\n# Access rule for {username}\n",
        f"user {username}\n",
        f"topic {topic_permission}\n"
    ]

    combined = "".join(filtered_lines).rstrip() + "\n" + "".join(new_block)
    with open(acl_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(combined.lstrip())


def parse_args():
    parser = argparse.ArgumentParser(
        description="Provision per-node or backend credentials and ACLs for Mosquitto."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--node-id",
        type=str,
        help="Target node identifier (e.g. 'node-1', 'node-2')"
    )
    group.add_argument(
        "--backend",
        action="store_true",
        help="Provision backend subscriber credentials ('ignis_backend')"
    )

    parser.add_argument(
        "--backend-user",
        type=str,
        default="ignis_backend",
        help="Username for backend subscriber (default: ignis_backend)"
    )
    parser.add_argument(
        "--password",
        type=str,
        default=None,
        help="Password for user (auto-generated if omitted)"
    )
    parser.add_argument(
        "--passwd-file",
        type=str,
        default=str(Path(__file__).resolve().parent.parent / "mosquitto" / "config" / "password.txt"),
        help="Path to Mosquitto password file"
    )
    parser.add_argument(
        "--acl-file",
        type=str,
        default=str(Path(__file__).resolve().parent.parent / "mosquitto" / "config" / "acl.conf"),
        help="Path to Mosquitto ACL file"
    )
    return parser.parse_args()


def main():
    args = parse_args()
    passwd_path = Path(args.passwd_file)
    acl_path = Path(args.acl_file)

    password = args.password or secrets.token_urlsafe(16)

    if args.backend:
        username = args.backend_user
        topic_rule = "read ignis/nodes/+/telemetry"
        role_desc = "Backend Ingestion Service (Read-Only Subscriber)"
    else:
        username = f"node_{args.node_id}"
        topic_rule = f"write ignis/nodes/{args.node_id}/telemetry"
        role_desc = f"Sensor Node '{args.node_id}' (Publish-Only Telemetry)"

    print("=" * 60)
    print("IGNIS CONTROL — MQTT Credential & ACL Provisioner")
    print("=" * 60)
    print(f"Role            : {role_desc}")
    print(f"Username        : {username}")
    print(f"Password        : {password}")
    print(f"ACL Rule        : topic {topic_rule}")
    print(f"Password File   : {passwd_path}")
    print(f"ACL File        : {acl_path}")
    print("=" * 60)

    # 1. Update password file
    update_password_file(passwd_path, username, password)
    print(f"[+] Password successfully written to {passwd_path}")

    # 2. Update ACL file
    update_acl_file(acl_path, username, topic_rule)
    print(f"[+] Topic ACL successfully updated in {acl_path}")
    print("=" * 60)

    if args.backend:
        print("[*] Update your environment variables / docker-compose.yml:")
        print(f"    MQTT_USER={username}")
        print(f"    MQTT_PASSWORD={password}")
    else:
        print("[*] Update your ESP32 node sketch or publisher command:")
        print(f"    const char* MQTT_USER     = \"{username}\";")
        print(f"    const char* MQTT_PASSWORD = \"{password}\";")
        print(f"    const int   MQTT_PORT     = 8883; // Use TLS")


if __name__ == "__main__":
    main()

