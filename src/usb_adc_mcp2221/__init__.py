"""MCP2221A USB GPIO/ADC/DAC/I2C support for OqlOS."""

from .driver import MCP2221, MCP2221Config
from .errors import MCP2221Error, MCP2221UnavailableError
from .models import AdcReading, DeviceInfo, HealthStatus

__all__ = [
    "AdcReading",
    "DeviceInfo",
    "HealthStatus",
    "MCP2221",
    "MCP2221Config",
    "MCP2221Error",
    "MCP2221UnavailableError",
]

__version__ = "0.1.0"
