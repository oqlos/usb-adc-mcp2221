"""USB HID and CDC discovery for Microchip MCP2221A devices."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from .models import DeviceInfo

MCP2221_VENDOR_ID = 0x04D8
MCP2221_PRODUCT_ID = 0x00DD


def _text(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode(errors="replace")
    return str(value or "")


def _uart_ports() -> list[str]:
    try:
        from serial.tools import list_ports  # type: ignore[import-untyped]
    except ImportError:
        return []
    return sorted(
        port.device
        for port in list_ports.comports()
        if port.vid == MCP2221_VENDOR_ID and port.pid == MCP2221_PRODUCT_ID
    )


def _hid_devices() -> list[dict[str, Any]]:
    try:
        import hid  # type: ignore[import-not-found]
    except ImportError:
        return []
    try:
        return list(hid.enumerate(MCP2221_VENDOR_ID, MCP2221_PRODUCT_ID))
    except OSError:
        return []


def _read_sysfs_text(entry: Path, name: str) -> str:
    try:
        return (entry / name).read_text().strip()
    except OSError:
        return ""


def _linux_sysfs_devices() -> list[DeviceInfo]:
    devices: list[DeviceInfo] = []
    for entry in Path("/sys/bus/usb/devices").glob("*"):
        try:
            vendor = int((entry / "idVendor").read_text().strip(), 16)
            product = int((entry / "idProduct").read_text().strip(), 16)
        except (OSError, ValueError):
            continue
        if (vendor, product) != (MCP2221_VENDOR_ID, MCP2221_PRODUCT_ID):
            continue

        devices.append(
            DeviceInfo(
                vendor_id=vendor,
                product_id=product,
                product=_read_sysfs_text(entry, "product"),
                manufacturer=_read_sysfs_text(entry, "manufacturer"),
                serial_number=_read_sysfs_text(entry, "serial"),
            )
        )
    return devices


def discover_devices() -> list[DeviceInfo]:
    """Return attached MCP2221A devices without changing GPIO/I2C state."""
    uart_ports = _uart_ports()
    hid_rows = _hid_devices()
    devices = [
        DeviceInfo(
            vendor_id=MCP2221_VENDOR_ID,
            product_id=MCP2221_PRODUCT_ID,
            product=_text(row.get("product_string")),
            manufacturer=_text(row.get("manufacturer_string")),
            serial_number=_text(row.get("serial_number")),
            hid_path=_text(row.get("path")),
            uart_port=uart_ports[index] if index < len(uart_ports) else "",
        )
        for index, row in enumerate(hid_rows)
    ]
    if not devices:
        devices = _linux_sysfs_devices()
        devices = [
            replace(device, uart_port=uart_ports[index] if index < len(uart_ports) else "")
            for index, device in enumerate(devices)
        ]
    return devices
