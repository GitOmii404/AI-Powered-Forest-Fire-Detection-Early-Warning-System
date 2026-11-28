# Mosquitto MQTT Broker Configuration

This directory contains configuration, credential templates, and security guidelines for the Eclipse Mosquitto MQTT broker used in **Ignis Control**.

---

## 1. Authentication & Per-Node Credentials

Anonymous access is **disabled** (`allow_anonymous false`).
All clients authenticate using individual credentials and are strictly authorized via topic ACLs (`mosquitto/config/acl.conf`):

- **Backend Ingestion User** (`ignis_backend`):
  Restricted to subscribe **only** to `ignis/nodes/+/telemetry`.
- **Field Node Users** (`node_<node_id>`):
  Restricted to publish **only** to `ignis/nodes/<node_id>/telemetry` and cannot subscribe to other traffic.

Provision new nodes or backend credentials using:
```bash
python scripts/provision_node.py --node-id node-1
python scripts/provision_node.py --backend --password your_secure_password
```

---

## 2. Network Isolation & TLS Listener (Port 8883)

- **Plaintext Port 1883**: Bound to the internal Docker network only (`expose: ["1883"]` in `docker-compose.yml`). External clients cannot reach port 1883.
- **Encrypted Port 8883 (MQTTS)**: Exposed publicly for edge sensor nodes (`ports: ["8883:8883"]`), encrypted via TLS 1.2 with certificates in `mosquitto/config/certs/`:
  - `cafile /mosquitto/config/certs/ca.crt`
  - `certfile /mosquitto/config/certs/server.crt`
  - `keyfile /mosquitto/config/certs/server.key`

To regenerate TLS certificates for testing or production deployment:
```bash
python scripts/generate_certs.py
```

