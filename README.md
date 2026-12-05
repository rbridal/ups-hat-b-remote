# Waveshare UPS HAT (B) Remote

Pi agent that reads a Waveshare UPS HAT (B) over I2C (INA219 at `0x42`) and publishes status to Home Assistant over MQTT.

Pair with [ha-ups-hat-b-remote](https://github.com/rbridal/ha-ups-hat-b-remote). Point `mqtt.host` at whichever Home Assistant owns this Pi (shop-ha or home-ha Mosquitto).

This repository is a scaffold. Implementation will mirror [ups-hat-e-remote](https://github.com/rbridal/ups-hat-e-remote), adapted for HAT (B).

## Related repositories

Rule of thumb: HAT on the HA box → use a local integration; HAT on a different Pi → install the remote service on that Pi and the remote integration in Home Assistant.

- [ups-hat-e-remote](https://github.com/rbridal/ups-hat-e-remote) — (E) counterpart of this agent.
- [ha-ups-hat-e-remote](https://github.com/rbridal/ha-ups-hat-e-remote) — Home Assistant integration for a remote UPS HAT (E) over MQTT.
- [ha-ups-hat-b-remote](https://github.com/rbridal/ha-ups-hat-b-remote) — Home Assistant integration for a remote UPS HAT (B) over MQTT.
- [homeassistant_waveshare_ups_hat_e](https://github.com/rbridal/homeassistant_waveshare_ups_hat_e) — local (E) integration when the HAT is attached to the HA host.

## Intended topics

| Topic | Retain | Payload |
|---|---|---|
| `{prefix}/state` | yes | JSON snapshot |
| `{prefix}/availability` | yes | `online` / `offline` (LWT) |

Default prefix: `ups-hat-b/<host>` (for shop-box: `ups-hat-b/shop-box`). Broker for shop-box is shop-ha Mosquitto at `172.31.0.20:1883`.

Do not commit `config.yaml` or MQTT credentials.
