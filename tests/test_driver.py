from __future__ import annotations

import pytest

import usb_adc_mcp2221.driver as driver_module
from usb_adc_mcp2221.driver import MCP2221, MCP2221Config
from usb_adc_mcp2221.errors import MCP2221Error
from usb_adc_mcp2221.models import DeviceInfo


class FakeBackend:
    name = "fake"

    def __init__(self, adc_values: list[int] | None = None) -> None:
        self.adc_values = iter(adc_values or [32_768])
        self.gpio_writes: list[tuple[int, bool]] = []
        self.dac_writes: list[int] = []

    def probe(self) -> None:
        return None

    def read_adc_16bit(self, channel: int) -> int:
        return next(self.adc_values)

    def read_gpio(self, pin: int) -> bool:
        return pin == 2

    def write_gpio(self, pin: int, value: bool) -> None:
        self.gpio_writes.append((pin, value))

    def scan_i2c(self) -> list[int]:
        return [0x48, 0x20, 0x48]

    def write_dac_16bit(self, value: int) -> None:
        self.dac_writes.append(value)


def test_adc_averaging_and_voltage_conversion() -> None:
    driver = MCP2221(MCP2221Config(reference_voltage=3.3), FakeBackend([32_000, 33_536]))

    reading = driver.read_adc(1, samples=2)

    assert reading.raw_16bit == 32_768
    assert reading.raw_10bit == 512
    assert reading.volts == 1.65
    assert reading.pin == "G1"


@pytest.mark.parametrize("channel", [0, 4, -1])
def test_adc_rejects_invalid_channel(channel: int) -> None:
    with pytest.raises(ValueError, match="ADC channel"):
        MCP2221(backend=FakeBackend()).read_adc(channel)


def test_adc_rejects_invalid_backend_value() -> None:
    with pytest.raises(MCP2221Error, match="invalid ADC value"):
        MCP2221(backend=FakeBackend([70_000])).read_adc(1)


def test_gpio_i2c_and_dac_are_validated() -> None:
    backend = FakeBackend()
    driver = MCP2221(backend=backend)

    assert driver.read_gpio(2) is True
    driver.write_gpio(0, True)
    assert backend.gpio_writes == [(0, True)]
    assert driver.scan_i2c() == [0x20, 0x48]
    assert driver.write_dac(31) == 65_535
    assert backend.dac_writes == [65_535]

    with pytest.raises(ValueError, match="GPIO pin"):
        driver.read_gpio(4)
    with pytest.raises(ValueError, match="DAC value"):
        driver.write_dac(32)


def test_health_requires_a_real_hid_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    device = DeviceInfo(0x04D8, 0x00DD)
    monkeypatch.setattr(driver_module, "discover_devices", lambda: [device])
    backend = FakeBackend()

    assert MCP2221(backend=backend).health().ok is True

    def fail_probe() -> None:
        raise MCP2221Error("HID timeout")

    monkeypatch.setattr(backend, "probe", fail_probe)
    health = MCP2221(backend=backend).health()

    assert health.ok is False
    assert health.status == "unavailable"
    assert "HID timeout" in health.message


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"reference_voltage": 0}, "reference_voltage"),
        ({"reference_voltage": 6}, "reference_voltage"),
        ({"reset_delay": -1}, "reset_delay"),
        ({"backend": "unknown"}, "backend"),
        ({"device_index": -1}, "device_index"),
        ({"open_timeout": -1}, "open_timeout"),
        ({"read_timeout_ms": 0}, "read_timeout_ms"),
        ({"command_retries": -1}, "command_retries"),
    ],
)
def test_configuration_validation(kwargs: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        MCP2221Config(**kwargs)
