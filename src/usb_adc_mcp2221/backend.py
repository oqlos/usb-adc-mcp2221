"""Hardware backend boundary; Blinka imports stay lazy and replaceable in tests."""

from __future__ import annotations

import os
import time
from contextlib import suppress
from typing import Any, Protocol

from .errors import MCP2221Error, MCP2221UnavailableError


class MCP2221Backend(Protocol):
    def read_adc_16bit(self, channel: int) -> int: ...

    def read_gpio(self, pin: int) -> bool: ...

    def write_gpio(self, pin: int, value: bool) -> None: ...

    def scan_i2c(self) -> list[int]: ...

    def write_dac_16bit(self, value: int) -> None: ...


class BlinkaBackend:
    """Adafruit Blinka implementation for the MCP2221A HID interface."""

    def __init__(self, reset_delay: float = 0.5) -> None:
        os.environ.setdefault("BLINKA_MCP2221", "1")
        os.environ.setdefault("BLINKA_MCP2221_RESET_DELAY", str(reset_delay))

    @staticmethod
    def _modules() -> tuple[Any, Any, Any]:
        try:
            import analogio  # type: ignore[import-not-found]
            import board  # type: ignore[import-not-found]
            import digitalio  # type: ignore[import-not-found]
        except (ImportError, RuntimeError, OSError) as error:
            raise MCP2221UnavailableError(
                "MCP2221A backend unavailable; install adafruit-blinka and hidapi, "
                "then check USB HID permissions"
            ) from error
        return board, digitalio, analogio

    def read_adc_16bit(self, channel: int) -> int:
        board, _, analogio = self._modules()
        analog = analogio.AnalogIn(getattr(board, f"G{channel}"))
        try:
            return int(analog.value)
        finally:
            analog.deinit()

    def read_gpio(self, pin: int) -> bool:
        board, digitalio, _ = self._modules()
        line = digitalio.DigitalInOut(getattr(board, f"G{pin}"))
        try:
            line.direction = digitalio.Direction.INPUT
            return bool(line.value)
        finally:
            line.deinit()

    def write_gpio(self, pin: int, value: bool) -> None:
        board, digitalio, _ = self._modules()
        line = digitalio.DigitalInOut(getattr(board, f"G{pin}"))
        try:
            line.direction = digitalio.Direction.OUTPUT
            line.value = value
        finally:
            line.deinit()

    def scan_i2c(self) -> list[int]:
        try:
            import board
        except (ImportError, RuntimeError, OSError) as error:
            raise MCP2221UnavailableError("MCP2221A I2C backend unavailable") from error
        bus = board.I2C()
        locked = False
        try:
            deadline = time.monotonic() + 1.0
            while not bus.try_lock():
                if time.monotonic() >= deadline:
                    raise MCP2221Error("timed out while acquiring the MCP2221A I2C bus")
                time.sleep(0.01)
            locked = True
            return list(bus.scan())
        finally:
            if locked:
                with suppress(RuntimeError):
                    bus.unlock()
            bus.deinit()

    def write_dac_16bit(self, value: int) -> None:
        board, _, analogio = self._modules()
        analog = analogio.AnalogOut(board.G3)
        try:
            analog.value = value
        finally:
            analog.deinit()
