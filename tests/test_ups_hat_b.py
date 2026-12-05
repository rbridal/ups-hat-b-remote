"""INA219 conversion, pack percent, MQTT payload, and the CHANGE_ME guard."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest
import yaml

import agent
import ups_hat_b
from ups_hat_b import (
    BUS_VOLTAGE_LSB_V,
    CALIBRATION,
    CONFIG_REGISTER,
    CURRENT_LSB_A,
    POWER_LSB_W,
    REG_BUS,
    REG_CALIBRATION,
    REG_CONFIG,
    REG_CURRENT,
    REG_POWER,
    SHUNT_OHMS,
    UPSHatB,
    battery_percent,
)

ROOT = Path(__file__).resolve().parents[1]


class FakeBus:
    def __init__(self) -> None:
        self.regs: dict[int, int] = {}
        self.writes: list[tuple[int, list[int]]] = []

    def write_i2c_block_data(self, addr: int, reg: int, data: list[int]) -> None:
        assert addr == 0x42
        assert len(data) == 2
        self.writes.append((reg, list(data)))
        self.regs[reg] = ((data[0] & 0xFF) << 8) | (data[1] & 0xFF)

    def read_i2c_block_data(self, addr: int, reg: int, length: int) -> list[int]:
        assert addr == 0x42
        assert length == 2
        value = self.regs.get(reg, 0) & 0xFFFF
        return [(value >> 8) & 0xFF, value & 0xFF]


def _hat(bus_counts: int, current_counts: int, power_counts: int) -> dict:
    bus = FakeBus()
    hat = UPSHatB(bus=bus)
    bus.regs[REG_BUS] = bus_counts & 0xFFFF
    bus.regs[REG_CURRENT] = current_counts & 0xFFFF
    bus.regs[REG_POWER] = power_counts & 0xFFFF
    return hat.read()


def test_config_register_and_calibration_match_waveshare_demo():
    # Cal = trunc(0.04096 / (current_lsb_A * Rshunt)) for the 0.1 ohm, 100 uA profile.
    assert int(0.04096 / (CURRENT_LSB_A * SHUNT_OHMS)) == 4096
    assert CALIBRATION == 4096
    assert CURRENT_LSB_A == 0.0001
    assert POWER_LSB_W == pytest.approx(20 * CURRENT_LSB_A)
    assert CONFIG_REGISTER == 0x3EEF
    assert BUS_VOLTAGE_LSB_V == 0.004

    bus = FakeBus()
    UPSHatB(bus=bus)
    assert (REG_CALIBRATION, [0x10, 0x00]) in bus.writes
    assert (REG_CONFIG, [0x3E, 0xEF]) in bus.writes


def test_bus_voltage_drops_status_bits_and_scales_by_4mv():
    # 7.400 V is 1850 steps of 4 mV. Low three bits are CNVR/OVF and must be ignored.
    raw = (1850 << 3) | 0b101
    reading = _hat(raw, 0, 0)
    assert reading["battery_voltage"] == 7.4


def test_current_is_signed_and_positive_means_charging():
    charging = _hat(1850 << 3, 5000, 1500)
    assert charging["battery_current"] == 0.5
    assert charging["power"] == 3.0
    assert charging["is_charging"] is True

    discharging = _hat(1850 << 3, (-2500) & 0xFFFF, 1000)
    assert discharging["battery_current"] == -0.25
    assert discharging["is_charging"] is False

    idle = _hat(1850 << 3, 0, 0)
    assert idle["battery_current"] == 0.0
    assert idle["is_charging"] is False

    full_scale_negative = _hat(0, 0x8000, 0)
    assert full_scale_negative["battery_current"] == round(-32768 * CURRENT_LSB_A, 4)
    assert full_scale_negative["is_charging"] is False

    one_lsb_negative = _hat(0, 0xFFFF, 0)
    assert one_lsb_negative["battery_current"] == -0.0001


def test_reading_has_only_the_hat_b_fields():
    reading = _hat(1850 << 3, 1000, 500)
    assert set(reading) == {
        "battery_voltage",
        "battery_current",
        "power",
        "battery_percent",
        "is_charging",
    }


@pytest.mark.parametrize(
    ("voltage", "expected"),
    [
        (6.0, 0.0),
        (8.4, 100.0),
        (7.2, 50.0),
        (6.6, 25.0),
        (5.0, 0.0),
        (9.0, 100.0),
        (6.1, 4.2),
    ],
)
def test_battery_percent_clamps_2s_pack(voltage, expected):
    assert battery_percent(voltage) == expected


def test_payload_shape_and_timestamp():
    cfg = {"device_id": "shop-box", "device_name": "Shop Box UPS"}
    reading = {
        "battery_voltage": 7.8,
        "battery_current": 0.42,
        "power": 3.276,
        "battery_percent": 75.0,
        "is_charging": True,
    }
    body = json.loads(agent._payload(cfg, reading))
    assert set(body) == {
        "device_id",
        "device_name",
        "ts",
        "battery_voltage",
        "battery_current",
        "power",
        "battery_percent",
        "is_charging",
    }
    assert body["device_id"] == "shop-box"
    assert body["device_name"] == "Shop Box UPS"
    assert body["battery_voltage"] == 7.8
    assert body["battery_current"] == 0.42
    assert body["power"] == 3.276
    assert body["battery_percent"] == 75.0
    assert body["is_charging"] is True
    stamp = datetime.fromisoformat(body["ts"])
    assert stamp.tzinfo is not None
    for banned in (
        "cell_voltage_1",
        "vbus_voltage",
        "vbus_current",
        "vbus_power",
        "remaining_capacity",
        "time_to_empty",
        "time_to_full",
        "online",
        "status",
    ):
        assert banned not in body


def test_payload_device_name_falls_back_to_id():
    body = json.loads(agent._payload({"device_id": "shop-box"}, {"battery_percent": 1}))
    assert body["device_name"] == "shop-box"


def test_topics_and_client_id():
    client_id, state, avail = agent._mqtt_settings({"device_id": "shop-box"})
    assert client_id == "ups-hat-b-shop-box"
    assert state == "ups-hat-b/shop-box/state"
    assert avail == "ups-hat-b/shop-box/availability"

    explicit = {
        "device_id": "shop-box",
        "mqtt": {"topic_prefix": "custom/shop-box/"},
    }
    _client, state, avail = agent._mqtt_settings(explicit)
    assert state == "custom/shop-box/state"
    assert avail == "custom/shop-box/availability"


def test_example_config_matches_shop_box():
    cfg = yaml.safe_load((ROOT / "config.example.yaml").read_text(encoding="utf-8"))
    assert cfg["device_id"] == "shop-box"
    assert cfg["device_name"] == "Shop Box UPS"
    assert agent._addr(cfg["i2c_addr"]) == 0x42
    assert cfg["i2c_bus"] == 1
    assert cfg["interval_seconds"] == 15
    assert cfg["mqtt"]["host"] == "172.31.0.20"
    assert cfg["mqtt"]["port"] == 1883
    assert cfg["mqtt"]["password"] == "CHANGE_ME"
    assert cfg["mqtt"]["topic_prefix"] == "ups-hat-b/shop-box"


def test_change_me_guard_exits_before_i2c(tmp_path, monkeypatch):
    opened = {"yes": False}

    class Boom:
        def __init__(self, *args, **kwargs):
            opened["yes"] = True
            raise AssertionError("I2C opened")

    monkeypatch.setattr(agent, "UPSHatB", Boom)
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        "device_id: shop-box\ndevice_name: Shop Box UPS\nmqtt:\n  password: CHANGE_ME\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="mqtt.password"):
        agent.main([str(cfg)])
    assert opened["yes"] is False


def test_blank_password_is_not_the_placeholder():
    agent._require_mqtt_password(None)
    agent._require_mqtt_password("")


def test_service_user_defaults_to_grok():
    unit = (ROOT / "ups-hat-b-remote.service").read_text(encoding="utf-8")
    assert "User=grok" in unit
    assert "Group=grok" in unit
    assert "User=dash" not in unit
    assert "/opt/ups-hat-b-remote" in unit

    script = (ROOT / "scripts/install.sh").read_text(encoding="utf-8")
    assert 'SERVICE_USER="${1:-grok}"' in script
    assert "CHANGE_ME" in script
    assert "dash" not in script
    assert "config.yaml" in (ROOT / ".gitignore").read_text(encoding="utf-8")
