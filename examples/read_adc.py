"""Minimal ADC example: PYTHONPATH=src python examples/read_adc.py."""

from __future__ import annotations

from usb_adc_mcp2221 import MCP2221

device = MCP2221()
for reading in device.read_all_adc(samples=8):
    print(f"{reading.pin}: {reading.volts:.4f} V ({reading.raw_10bit}/1023)")
