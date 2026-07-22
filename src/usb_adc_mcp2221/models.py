"""Stable data contracts shared by the library, CLI and HTTP API."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class DeviceInfo:
    vendor_id: int
    product_id: int
    product: str = ""
    manufacturer: str = ""
    serial_number: str = ""
    hid_path: str = ""
    uart_port: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AdcReading:
    channel: int
    pin: str
    raw_10bit: int
    raw_16bit: int
    volts: float
    reference_voltage: float
    samples: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class HealthStatus:
    ok: bool
    status: str
    message: str
    devices: tuple[DeviceInfo, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "status": self.status,
            "message": self.message,
            "devices": [device.to_dict() for device in self.devices],
        }
