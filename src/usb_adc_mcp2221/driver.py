"""Validated, backend-independent MCP2221A operations."""

from __future__ import annotations

import time
from dataclasses import dataclass

from .backend import BlinkaBackend, EasyMCP2221Backend, MCP2221Backend
from .discovery import discover_devices
from .errors import MCP2221Error
from .models import AdcReading, HealthStatus

ADC_CHANNELS = (1, 2, 3)
GPIO_PINS = (0, 1, 2, 3)


@dataclass(frozen=True)
class MCP2221Config:
    reference_voltage: float = 3.3
    reset_delay: float = 0.5
    backend: str = "easy"
    device_index: int = 0
    usb_serial: str | None = None
    scan_serial: bool = False
    open_timeout: float = 1.0
    read_timeout_ms: int = 250
    command_retries: int = 0

    def __post_init__(self) -> None:
        if not 0 < self.reference_voltage <= 5.5:
            raise ValueError("reference_voltage must be between 0 and 5.5 V")
        if self.reset_delay < 0:
            raise ValueError("reset_delay cannot be negative")
        if self.backend not in {"easy", "blinka"}:
            raise ValueError("backend must be 'easy' or 'blinka'")
        if self.device_index < 0:
            raise ValueError("device_index cannot be negative")
        if self.open_timeout < 0:
            raise ValueError("open_timeout cannot be negative")
        if self.read_timeout_ms <= 0:
            raise ValueError("read_timeout_ms must be positive")
        if self.command_retries < 0:
            raise ValueError("command_retries cannot be negative")


class MCP2221:
    def __init__(
        self,
        config: MCP2221Config | None = None,
        backend: MCP2221Backend | None = None,
    ) -> None:
        self.config = config or MCP2221Config()
        self.backend = backend or self._configured_backend()

    def _configured_backend(self) -> MCP2221Backend:
        if self.config.backend == "blinka":
            return BlinkaBackend(self.config.reset_delay)
        return EasyMCP2221Backend(
            reference_voltage=self.config.reference_voltage,
            device_index=self.config.device_index,
            usb_serial=self.config.usb_serial,
            scan_serial=self.config.scan_serial,
            open_timeout=self.config.open_timeout,
            read_timeout_ms=self.config.read_timeout_ms,
            command_retries=self.config.command_retries,
        )

    @staticmethod
    def _adc_channel(channel: int) -> int:
        if channel not in ADC_CHANNELS:
            raise ValueError("ADC channel must be 1, 2 or 3 (pins G1-G3)")
        return channel

    @staticmethod
    def _gpio_pin(pin: int) -> int:
        if pin not in GPIO_PINS:
            raise ValueError("GPIO pin must be 0, 1, 2 or 3 (pins G0-G3)")
        return pin

    def read_adc(self, channel: int, samples: int = 1, sample_delay: float = 0.0) -> AdcReading:
        channel = self._adc_channel(channel)
        if not 1 <= samples <= 10_000:
            raise ValueError("samples must be between 1 and 10000")
        if sample_delay < 0:
            raise ValueError("sample_delay cannot be negative")

        values: list[int] = []
        for index in range(samples):
            value = int(self.backend.read_adc_16bit(channel))
            if not 0 <= value <= 65_535:
                raise MCP2221Error(f"backend returned invalid ADC value: {value}")
            values.append(value)
            if sample_delay and index + 1 < samples:
                time.sleep(sample_delay)

        raw_16bit = round(sum(values) / len(values))
        # Blinka expands MCP2221A's native 10-bit value by exactly 64. The
        # EasyMCP2221 adapter uses the same compatibility representation.
        raw_10bit = round(raw_16bit / 64)
        if not 0 <= raw_10bit <= 1023:
            raise MCP2221Error(f"backend returned invalid native ADC value: {raw_10bit}")
        volts = raw_10bit * self.config.reference_voltage / 1024
        return AdcReading(
            channel=channel,
            pin=f"G{channel}",
            raw_10bit=raw_10bit,
            raw_16bit=raw_16bit,
            volts=round(volts, 6),
            reference_voltage=self.config.reference_voltage,
            samples=samples,
        )

    def read_all_adc(self, samples: int = 1) -> list[AdcReading]:
        return [self.read_adc(channel, samples=samples) for channel in ADC_CHANNELS]

    def read_gpio(self, pin: int) -> bool:
        return self.backend.read_gpio(self._gpio_pin(pin))

    def write_gpio(self, pin: int, value: bool) -> None:
        self.backend.write_gpio(self._gpio_pin(pin), bool(value))

    def scan_i2c(self) -> list[int]:
        return sorted(set(int(address) for address in self.backend.scan_i2c()))

    def write_dac(self, raw_5bit: int) -> int:
        if not 0 <= raw_5bit <= 31:
            raise ValueError("DAC value must be between 0 and 31")
        raw_16bit = round(raw_5bit * 65_535 / 31)
        self.backend.write_dac_16bit(raw_16bit)
        return raw_16bit

    def health(self) -> HealthStatus:
        devices = tuple(discover_devices())
        if not devices:
            return HealthStatus(False, "unavailable", "MCP2221A USB device not detected", devices)
        try:
            self.backend.probe()
        except MCP2221Error as error:
            return HealthStatus(
                False,
                "unavailable",
                f"MCP2221A detected but HID communication failed: {error}",
                devices,
            )
        return HealthStatus(
            True,
            "connected",
            f"MCP2221A USB HID device ready through {self.backend.name}",
            devices,
        )

    def capabilities(self) -> dict[str, object]:
        return {
            "product": "Adafruit MCP2221A breakout 4471",
            "backend": self.backend.name,
            "usb": {"vendor_id": "0x04d8", "product_id": "0x00dd"},
            "adc_reference_voltage_assumed": self.config.reference_voltage,
            "logic_voltage_hardware_default": 3.3,
            "gpio": ["G0", "G1", "G2", "G3"],
            "adc": {"pins": ["G1", "G2", "G3"], "native_bits": 10, "api_bits": 16},
            "dac": {"pins": ["G2", "G3"], "native_bits": 5, "shared_output": True},
            "i2c": {"connector": "STEMMA QT / Qwiic", "pullups_ohm": 5100},
            "uart": {"transport": "USB CDC", "separate_from_hid": True},
        }
