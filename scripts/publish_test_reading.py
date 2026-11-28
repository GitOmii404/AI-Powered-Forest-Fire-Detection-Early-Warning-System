"""
Ignis Control: ML-Free MQTT Telemetry Test Publisher

Publishes simulated or manual telemetry JSON payloads to the MQTT broker
topic: ignis/nodes/<node_id>/telemetry

Dependencies: paho-mqtt (no ML dependencies required)

Usage:
    python scripts/publish_test_reading.py --node-id node-1 --temp 35.5 --smoke 45
    python scripts/publish_test_reading.py --node-id node-2 --flame --temp 75 --smoke 350
    python scripts/publish_test_reading.py --node-id node-1 --count 5 --interval 2.0
"""

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime

try:
    import paho.mqtt.client as mqtt
except ImportError:
    print("[ERROR] paho-mqtt is not installed. Run: pip install paho-mqtt>=2.0.0")
    sys.exit(1)


def parse_args():
    parser = argparse.ArgumentParser(description="Publish test sensor telemetry to MQTT broker.")
    parser.add_argument("--node-id", default="node-1", help="Target node identifier (default: node-1)")
    parser.add_argument("--host", default=os.getenv("MQTT_BROKER_HOST", "localhost"), help="MQTT broker host")
    parser.add_argument("--port", type=int, default=int(os.getenv("MQTT_BROKER_PORT", "1883")), help="MQTT broker port")
    parser.add_argument("--user", default=None, help="MQTT username (default: node_<node-id>)")
    parser.add_argument("--password", default=os.getenv("MQTT_PASSWORD", "ignis_secret"), help="MQTT password")
    parser.add_argument("--ca-cert", default=None, help="Path to CA certificate for TLS (port 8883)")

    # Sensor measurements
    parser.add_argument("--temp", type=float, default=28.5, help="Temperature in Celsius (default: 28.5)")
    parser.add_argument("--humidity", type=float, default=42.0, help="Relative humidity %% (default: 42.0)")
    parser.add_argument("--smoke", type=float, default=15.0, help="Smoke sensor value (default: 15.0)")
    parser.add_argument("--wind-speed", type=float, default=12.0, help="Wind speed km/h (default: 12.0)")
    parser.add_argument("--wind-direction", default="NE", help="Wind direction (default: NE)")
    parser.add_argument("--flame", action="store_true", help="Set flame sensor detected to True")
    parser.add_argument("--battery", type=float, default=95.0, help="Battery level %% (default: 95.0)")

    # Geographic coordinates
    parser.add_argument("--lat", type=float, default=19.0520, help="Node latitude (default: 19.0520)")
    parser.add_argument("--lon", type=float, default=73.8610, help="Node longitude (default: 73.8610)")

    # Repetition
    parser.add_argument("--count", type=int, default=1, help="Number of messages to publish (default: 1)")
    parser.add_argument("--interval", type=float, default=1.0, help="Interval between messages in seconds")

    return parser.parse_args()


def main():
    args = parse_args()
    topic = f"ignis/nodes/{args.node_id}/telemetry"

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"ignis_test_pub_{int(time.time())}"
    )

    username = args.user or f"node_{args.node_id}"

    if username and args.password:
        client.username_pw_set(username, args.password)

    if args.ca_cert or args.port == 8883:
        ca_path = args.ca_cert or "mosquitto/config/certs/ca.crt"
        if os.path.exists(ca_path):
            client.tls_set(ca_certs=ca_path)
            client.tls_insecure_set(True)

    print(f"[*] Connecting to MQTT broker at {args.host}:{args.port} as user '{username}'...")
    try:
        client.connect(args.host, args.port, keepalive=60)
        client.loop_start()
    except Exception as e:  # noqa: BLE001
        print(f"[!] Failed to connect to MQTT broker at {args.host}:{args.port}: {e}")
        print("    Ensure the broker is running (e.g., 'docker-compose up -d mqtt').")
        sys.exit(1)

    print(f"[+] Connected! Publishing {args.count} message(s) to '{topic}'...")

    for i in range(args.count):
        payload = {
            "temperature": args.temp,
            "humidity": args.humidity,
            "smoke_ppm": args.smoke,
            "wind_speed": args.wind_speed,
            "wind_direction": args.wind_direction,
            "flame": args.flame,
            "battery": args.battery,
            "ts": datetime.now(UTC).isoformat(),
            "latitude": args.lat,
            "longitude": args.lon
        }

        payload_bytes = json.dumps(payload).encode("utf-8")
        result = client.publish(topic, payload_bytes, qos=1)
        result.wait_for_publish(timeout=5.0)

        print(
            f"  [{i+1}/{args.count}] Published: temp={payload['temperature']}C, "
            f"hum={payload['humidity']}%, smoke={payload['smoke_ppm']}, flame={payload['flame']}"
        )

        if i < args.count - 1 and args.interval > 0:
            time.sleep(args.interval)

    client.loop_stop()
    client.disconnect()
    print("[OK] Test telemetry published successfully.")


if __name__ == "__main__":
    main()
