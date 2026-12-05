# Waveshare UPS HAT (B) Remote

Reads a Waveshare UPS HAT (B) on a Raspberry Pi (INA219 at I2C `0x42` on bus 1) and publishes pack voltage, current, power, and state of charge to Home Assistant over MQTT.

Pair with [ha-ups-hat-b-remote](https://github.com/rbridal/ha-ups-hat-b-remote). Point `mqtt.host` at whichever Home Assistant owns this Pi (shop-ha or home-ha Mosquitto).

## Related repositories

Rule of thumb: HAT on the HA box → use a local integration; HAT on a different Pi → install the remote service on that Pi and the remote integration in Home Assistant.

- [ups-hat-e-remote](https://github.com/rbridal/ups-hat-e-remote) — (E) counterpart of this agent.
- [ha-ups-hat-e-remote](https://github.com/rbridal/ha-ups-hat-e-remote) — Home Assistant integration for a remote UPS HAT (E) over MQTT.
- [ha-ups-hat-b-remote](https://github.com/rbridal/ha-ups-hat-b-remote) — Home Assistant integration for a remote UPS HAT (B) over MQTT.
- [homeassistant_waveshare_ups_hat_e](https://github.com/rbridal/homeassistant_waveshare_ups_hat_e) — local (E) integration when the HAT is attached to the HA host.

## Topics

| Topic | Retain | Payload |
|---|---|---|
| `{prefix}/state` | yes | JSON snapshot below |
| `{prefix}/availability` | yes | `online` / `offline` (LWT) |

Default prefix is `ups-hat-b/<device_id>` (shop-box: `ups-hat-b/shop-box`). The MQTT client id is `ups-hat-b-<device_id>`. Both state and availability are published at QoS 1 and retained. The process sets a last-will `offline` on the availability topic and publishes `online` after connect and after each good reading. A clean shutdown publishes `offline`.

## MQTT payload

`{prefix}/state` is one JSON object:

| Field | Unit | Meaning |
|---|---|---|
| `device_id` | | Config `device_id` |
| `device_name` | | Config `device_name`, or `device_id` when the name is blank |
| `ts` | | UTC time of the reading, ISO-8601 |
| `battery_voltage` | V | INA219 bus voltage, `(register >> 3) * 0.004` |
| `battery_current` | A | Signed. Positive means the pack is charging; negative means it is feeding the Pi |
| `power` | W | INA219 power register |
| `battery_percent` | % | 2S 18650 estimate, `clamp((V - 6.0) / 2.4 * 100, 0, 100)` |
| `is_charging` | bool | `true` when `battery_current` is positive |

```json
{
  "device_id": "shop-box",
  "device_name": "Shop Box UPS",
  "ts": "2026-12-05T13:30:00+00:00",
  "battery_voltage": 7.8,
  "battery_current": 0.42,
  "power": 3.276,
  "battery_percent": 75.0,
  "is_charging": true
}
```

The gauge is programmed the way Waveshare's HAT (B) demo programs it (`set_calibration_32V_2A` in the wiki sample): 0.1 ohm shunt, calibration register `4096`, current LSB 100 µA, power LSB 2 mW, config register `0x3EEF` (32 V range, PGA /8, 12-bit / 32-sample averaging, continuous shunt and bus).

## Install on a Pi

Enable I2C and reboot once (`sudo raspi-config`, Interface Options → I2C). The service user needs to be able to open `/dev/i2c-1`. The unit adds the `i2c` and `dialout` groups for the process. `scripts/99-i2c.rules` is the matching udev rule if those nodes are not already group `i2c`.

Install `python3-venv` if the image does not have it (`sudo apt-get install python3-venv`).

From a checkout on the Pi (the script copies that checkout; it does not clone):

```bash
bash scripts/install.sh
```

That installs to `/opt/ups-hat-b-remote` as user `grok`, builds the venv, installs `ups-hat-b-remote.service`, and stops before start if `config.yaml` still contains `CHANGE_ME`. Pass another user as the first argument (`bash scripts/install.sh someuser`) to override the default.

Edit `/opt/ups-hat-b-remote/config.yaml` (mode 600). Set `mqtt.password`, or clear it if the broker allows anonymous clients. Broker for shop-box is shop-ha Mosquitto at `172.31.0.20:1883`. A house Pi uses home-ha at `172.31.0.30:1883`.

Then:

```bash
sudo systemctl enable --now ups-hat-b-remote
```

One-shot read (no MQTT):

```bash
/opt/ups-hat-b-remote/venv/bin/python /opt/ups-hat-b-remote/agent.py --once
```

Do not commit `config.yaml` or MQTT credentials.
