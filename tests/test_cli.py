from __future__ import annotations

import io
import json

from usb_adc_mcp2221.cli import run
from usb_adc_mcp2221.driver import MCP2221, MCP2221Config
from usb_adc_mcp2221.models import HealthStatus

from .test_driver import FakeBackend


class FakeDriver(MCP2221):
    def __init__(self, config: MCP2221Config) -> None:
        super().__init__(config, FakeBackend())

    def health(self) -> HealthStatus:
        return HealthStatus(True, "connected", "test", ())


def factory(config: MCP2221Config) -> MCP2221:
    return FakeDriver(config)


def test_health_is_json() -> None:
    stdout = io.StringIO()

    assert run(["health"], driver_factory=factory, stdout=stdout) == 0
    assert json.loads(stdout.getvalue())["status"] == "connected"


def test_gpio_write_requires_explicit_confirmation() -> None:
    stderr = io.StringIO()

    assert run(["gpio-write", "0", "1"], driver_factory=factory, stderr=stderr) == 2
    assert "--confirm-output" in json.loads(stderr.getvalue())["error"]
