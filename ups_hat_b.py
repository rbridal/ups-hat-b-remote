"""I2C reader for the Waveshare UPS HAT (B).

The gauge is an INA219 at 0x42. Scaling follows Waveshare's published demo
``UPS_HAT_B/INA219.py`` (``set_calibration_32V_2A``) from
https://files.waveshare.com/upload/4/4a/UPS_HAT_B.7z , which the HAT (B) wiki
ships as the sample:

- shunt 0.1 ohm (R1 on the HAT (B) schematic)
- current LSB 100 uA (0.0001 A); the demo stores this as 0.1 mA per bit
- calibration register 4096
- power LSB 2 mW (0.002 W), which is 20 times the current LSB
- config 0x3EEF: 32 V bus range, PGA /8 (320 mV), 12-bit averages of 32
  samples on both ADCs, shunt and bus continuous

Bus voltage is ``(register >> 3) * 0.004`` volts. Current is a signed count
times the current LSB. Positive current means the pack is charging. Percent
for the 2S 18650 pack is ``clamp((V - 6.0) / 2.4 * 100, 0, 100)``, the same
formula the demo prints.
"""
from __future__ import annotations

from typing import Any

DEFAULT_ADDR = 0x42
DEFAULT_BUS = 1

REG_CONFIG = 0x00
REG_SHUNT = 0x01
REG_BUS = 0x02
REG_POWER = 0x03
REG_CURRENT = 0x04
REG_CALIBRATION = 0x05

# Demo set_calibration_32V_2A(). Current LSB is 100 uA; power LSB is 20x that.
SHUNT_OHMS = 0.1
CURRENT_LSB_A = 0.0001
POWER_LSB_W = 0.002
CALIBRATION = 4096
BUS_VOLTAGE_LSB_V = 0.004

# Config bits from the demo's BusVoltageRange / Gain / ADCResolution / Mode.
_RANGE_32V = 0x01
_GAIN_8_320MV = 0x03
_ADC_12BIT_32S = 0x0D
_MODE_SHUNT_BUS_CONTINUOUS = 0x07
CONFIG_REGISTER = (
    (_RANGE_32V << 13)
    | (_GAIN_8_320MV << 11)
    | (_ADC_12BIT_32S << 7)
    | (_ADC_12BIT_32S << 3)
    | _MODE_SHUNT_BUS_CONTINUOUS
)

PACK_EMPTY_V = 6.0
PACK_SPAN_V = 2.4


def battery_percent(voltage_v: float) -> float:
    """State of charge for a 2S 18650 pack, clamped to 0..100."""
    pct = (voltage_v - PACK_EMPTY_V) / PACK_SPAN_V * 100.0
    if pct < 0.0:
        pct = 0.0
    elif pct > 100.0:
        pct = 100.0
    return round(pct, 1)


def _s16(value: int) -> int:
    value &= 0xFFFF
    if value & 0x8000:
        return value - 0x10000
    return value


class UPSHatB:
    """INA219 reader for the UPS HAT (B) at 0x42."""

    def __init__(self, i2c_bus: int = DEFAULT_BUS, addr: int = DEFAULT_ADDR, bus: Any = None) -> None:
        self.addr = addr
        if bus is None:
            try:
                import smbus2 as smbus
            except ImportError:  # pragma: no cover
                import smbus
            bus = smbus.SMBus(i2c_bus)
        self.bus = bus
        self.configure()

    def configure(self) -> None:
        """Program the demo's calibration and config registers."""
        self._write(REG_CALIBRATION, CALIBRATION)
        self._write(REG_CONFIG, CONFIG_REGISTER)

    def read(self) -> dict[str, Any]:
        # The current and power registers read as zero until calibration is set.
        # Rewrite it each sample; the demo does the same before measuring.
        self._write(REG_CALIBRATION, CALIBRATION)
        voltage = round((self._read(REG_BUS) >> 3) * BUS_VOLTAGE_LSB_V, 3)
        current = round(_s16(self._read(REG_CURRENT)) * CURRENT_LSB_A, 4)
        power = round(self._read(REG_POWER) * POWER_LSB_W, 3)
        return {
            "battery_voltage": voltage,
            "battery_current": current,
            "power": power,
            "battery_percent": battery_percent(voltage),
            "is_charging": current > 0,
        }

    def _write(self, reg: int, value: int) -> None:
        value &= 0xFFFF
        self.bus.write_i2c_block_data(self.addr, reg, [(value >> 8) & 0xFF, value & 0xFF])

    def _read(self, reg: int) -> int:
        data = self.bus.read_i2c_block_data(self.addr, reg, 2)
        return ((data[0] & 0xFF) << 8) | (data[1] & 0xFF)
