from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from usb_adc_mcp2221.backend import EasyMCP2221Backend
from usb_adc_mcp2221.errors import MCP2221Error


class FakeNotAckError(Exception):
    pass


class FakeHidHandler:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


class FakeDevice:
    def __init__(
        self,
        *,
        adc_values: tuple[int, int, int] = (100, 200, 1023),
        adc_error: Exception | None = None,
    ) -> None:
        self.adc_values = adc_values
        self.adc_error = adc_error
        self.hidhandler = FakeHidHandler()
        self.adc_configs: list[dict[str, Any]] = []
        self.pin_configs: list[dict[str, Any]] = []
        self.dac_configs: list[dict[str, Any]] = []
        self.dac_writes: list[int] = []

    def ADC_config(self, **kwargs: Any) -> None:
        self.adc_configs.append(kwargs)

    def set_pin_function(self, **kwargs: Any) -> None:
        self.pin_configs.append(kwargs)

    def ADC_read(self) -> tuple[int, int, int]:
        if self.adc_error is not None:
            error, self.adc_error = self.adc_error, None
            raise error
        return self.adc_values

    def GPIO_read(self) -> tuple[int, int, int, int]:
        return (0, 1, 0, 1)

    def I2C_read(self, address: int) -> bytes:
        if address not in (0x20, 0x48):
            raise FakeNotAckError
        return b"\x00"

    def DAC_config(self, **kwargs: Any) -> None:
        self.dac_configs.append(kwargs)

    def DAC_write(self, value: int) -> None:
        self.dac_writes.append(value)


def device_factory(
    devices: list[FakeDevice],
    calls: list[dict[str, Any]],
) -> Callable[..., FakeDevice]:
    def create(**kwargs: Any) -> FakeDevice:
        calls.append(kwargs)
        return devices.pop(0)

    return create


def test_easy_backend_uses_bounded_device_configuration_and_native_adc() -> None:
    device = FakeDevice()
    calls: list[dict[str, Any]] = []
    backend = EasyMCP2221Backend(
        reference_voltage=3.3,
        device_index=2,
        usb_serial="sensor-a",
        scan_serial=True,
        open_timeout=1.5,
        read_timeout_ms=200,
        command_retries=1,
        device_factory=device_factory([device], calls),
        not_ack_error=FakeNotAckError,
    )

    assert backend.read_adc_16bit(3) == 1023 * 64
    assert calls == [
        {
            "devnum": 2,
            "usbserial": "sensor-a",
            "scan_serial": True,
            "open_timeout": 1.5,
            "read_timeout": 200,
            "cmd_retries": 1,
        }
    ]
    assert device.adc_configs == [{"ref": "VDD", "vdd": 3.3}]
    assert device.pin_configs[0] == {"gp1": "ADC", "gp2": "ADC", "gp3": "ADC"}


def test_easy_backend_supports_gpio_i2c_and_dac_without_retrying_writes() -> None:
    device = FakeDevice()
    backend = EasyMCP2221Backend(
        device_factory=lambda **_: device,
        not_ack_error=FakeNotAckError,
    )

    assert backend.read_gpio(1) is True
    backend.write_gpio(0, True)
    assert backend.scan_i2c() == [0x20, 0x48]
    backend.write_dac_16bit(65_535)

    assert {"gp1": "GPIO_IN"} in device.pin_configs
    assert {"gp0": "GPIO_OUT", "out0": True} in device.pin_configs
    assert {"gp3": "DAC"} in device.pin_configs
    assert device.dac_configs == [{"ref": "VDD", "vdd": 3.3}]
    assert device.dac_writes == [31]


def test_easy_backend_reopens_device_after_read_failure() -> None:
    first = FakeDevice(adc_error=OSError("USB disconnected"))
    second = FakeDevice(adc_values=(512, 0, 0))
    calls: list[dict[str, Any]] = []
    backend = EasyMCP2221Backend(
        device_factory=device_factory([first, second], calls),
        not_ack_error=FakeNotAckError,
    )

    assert backend.read_adc_16bit(1) == 512 * 64
    assert first.hidhandler.closed is True
    assert len(calls) == 2


def test_easy_backend_reports_a_bounded_read_failure() -> None:
    first = FakeDevice(adc_error=OSError("first"))
    second = FakeDevice(adc_error=OSError("second"))
    backend = EasyMCP2221Backend(
        device_factory=device_factory([first, second], []),
        not_ack_error=FakeNotAckError,
    )

    with pytest.raises(MCP2221Error, match="ADC read failed: second"):
        backend.read_adc_16bit(1)
