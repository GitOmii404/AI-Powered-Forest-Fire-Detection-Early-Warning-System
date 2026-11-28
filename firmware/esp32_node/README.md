# Ignis Control: ESP32 Edge Sensor Node Firmware

This directory contains the edge firmware for physical wireless sensor nodes monitoring forest microclimates and transmitting telemetry over MQTT.

---

## 1. Hardware Bill of Materials (BOM)

| Component | Interface | Pin (ESP32) | Notes |
| :--- | :--- | :--- | :--- |
| **ESP-WROOM-32** Dev Kit | Microcontroller | - | 2.4 GHz Wi-Fi + BLE |
| **DHT22 (AM2302)** | Single-bus Digital | `GPIO 4` | Temperature (-40 to 80°C) & Relative Humidity |
| **MQ-2 Gas / Smoke Sensor** | Analog ADC | `GPIO 34` (`ADC1_CH6`) | Gas & smoke ionization sensor |
| **Infrared Flame Sensor** | Digital Output (DO) | `GPIO 5` | Detects flame emission (760nm - 1100nm) |
| **Battery Divider** | Analog ADC | `GPIO 36` (`ADC1_CH0`) | 100kΩ / 100kΩ voltage divider from LiPo cell |

---

## 2. Wiring Diagram

```
       ESP32 Node
   +------------------+
   |             GPIO4|<----> DHT22 Data (with 10k pull-up to 3.3V)
   |            GPIO34|<----  MQ-2 Analog Output (A0)
   |             GPIO5|<----  Flame Sensor Digital Output (DO)
   |            GPIO36|<----  LiPo Battery Divider Midpoint
   |              3.3V|-----> DHT22 VCC, Flame VCC
   |                5V|-----> MQ-2 VCC (requires 5V for internal heater!)
   |               GND|-----> Common Ground (All sensors + ESP32)
   +------------------+
```

> **Warning**: The MQ-2 internal heater coil requires **5V** and draws ~150-180 mA. Do not power the heater directly from the 3.3V rail.

---

## 3. Required Arduino Libraries

Install these via the Arduino Library Manager or PlatformIO:
- **PubSubClient** by Nick O'Leary
- **DHT sensor library** by Adafruit
- **Adafruit Unified Sensor**
- **ArduinoJson** by Benoît Blanchon (v6.x or v7.x)

---

## 4. Telemetry Payload Format

The node publishes to MQTT topic:
```
ignis/nodes/<node_id>/telemetry
```

JSON payload structure:
```json
{
  "temperature": 28.5,
  "humidity": 42.1,
  "smoke_ppm": 45.0,
  "wind_speed": 0.0,
  "wind_direction": "NE",
  "flame": false,
  "battery": 94.2,
  "ts": 128450,
  "latitude": 19.0520,
  "longitude": 73.8610
}
```

---

## 5. Security & TLS Configuration (Port 8883)

Nodes communicate securely over **TLS on port 8883 (MQTTS)** using per-node credentials and topic-level ACL restrictions:

1. **Node Provisioning**:
   Each physical node must be provisioned with its own unique credentials before connecting:
   ```bash
   python scripts/provision_node.py --node-id node-1
   ```
   This generates a user `node_node-1` in `mosquitto/config/password.txt` and an ACL rule in `mosquitto/config/acl.conf`:
   ```conf
   user node_node-1
   topic write ignis/nodes/node-1/telemetry
   ```
   The node is restricted to publish **only** to its own telemetry topic and cannot subscribe to other network traffic.

2. **TLS Root Certificate**:
   - The sketch utilizes `WiFiClientSecure` to encrypt all telemetry in transit.
   - Copy the PEM root CA certificate from `mosquitto/config/certs/ca.crt` into the `ROOT_CA_CERT` string constant in `esp32_node.ino`.
   - Set `MQTT_PORT = 8883`.

---

## 6. Sensor Calibration Status (IMPORTANT: TODO)

> [!WARNING]
> **MQ-2 Smoke/Gas readings in this sketch are UNCALIBRATED raw ADC readings.**
> Do **NOT** present or interpret them as laboratory-certified parts-per-million (ppm).

### Why MQ-2 Readings Are Not Calibrated:
1. **Preheat Requirement**: The tin dioxide ($SnO_2$) heating layer requires a 24- to 48-hour burn-in period before stable electrical characteristics are reached.
2. **Clean-Air Baseline ($R_0$)**: Sensor resistance in clean air ($R_0$) must be measured individually per physical sensor at known temperature/humidity:
   $$R_s = \frac{V_{in} - V_{out}}{V_{out}} \cdot R_L$$
   $$R_0 = \frac{R_s}{\text{clean\_air\_factor}}$$
3. **Logarithmic Sensitivity Curves**: Real smoke/LPG/CO ppm requires computing the ratio $R_s / R_0$ and applying exponential regression parameters $(a, b)$ from the MQ-2 datasheet:
   $$\text{ppm} = a \cdot \left(\frac{R_s}{R_0}\right)^b$$
4. **Environmental Compensation**: Temperature and humidity alter semiconductor surface resistance and require lookup-table compensation curves.

For production deployment, a dedicated multi-point calibration step must be conducted in an environmental chamber before assigning certified ppm values.

