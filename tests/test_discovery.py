from __future__ import annotations

from usb_adc_mcp2221 import discovery


def test_discovery_combines_hid_and_uart(monkeypatch) -> None:
    monkeypatch.setattr(
        discovery,
        "_hid_devices",
        lambda: [
            {
                "product_string": "MCP2221A",
                "manufacturer_string": b"Microchip Technology Inc.",
                "serial_number": "ABC",
                "path": b"/dev/hidraw7",
            }
        ],
    )
    monkeypatch.setattr(discovery, "_uart_ports", lambda: ["/dev/ttyACM2"])

    devices = discovery.discover_devices()

    assert len(devices) == 1
    assert devices[0].vendor_id == 0x04D8
    assert devices[0].product_id == 0x00DD
    assert devices[0].hid_path == "/dev/hidraw7"
    assert devices[0].uart_port == "/dev/ttyACM2"
