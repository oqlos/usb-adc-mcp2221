"""Hardware backend boundary with direct EasyMCP2221 and Blinka adapters."""

from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from typing import Any, Protocol

from .errors import MCP2221Error, MCP2221UnavailableError

DeviceFactory = Callable[..., Any]


class MCP2221Backend(Protocol):
    name: str

    def probe(self) -> None: ...

    def read_adc_16bit(self, channel: int) -> int: ...

    def read_gpio(self, pin: int) -> bool: ...

    def write_gpio(self, pin: int, value: bool) -> None: ...

    def scan_i2c(self) -> list[int]: ...

    def write_dac_16bit(self, value: int) -> None: ...


class BlinkaBackend:
    """Adafruit Blinka implementation for the MCP2221A HID interface."""

    name = "blinka"

    def __init__(self, reset_delay: float = 0.5) -> None:
        os.environ.setdefault("BLINKA_MCP2221", "1")
        os.environ.setdefault("BLINKA_MCP2221_RESET_DELAY", str(reset_delay))

    @staticmethod
    def _modules() -> tuple[Any, Any, Any]:
        try:
            import analogio
            import board
            import digitalio
        except (ImportError, RuntimeError, OSError) as error:
            raise MCP2221UnavailableError(
                "MCP2221A backend unavailable; install adafruit-blinka and hidapi, "
                "then check USB HID permissions"
            ) from error
        return board, digitalio, analogio

    def probe(self) -> None:
        self._modules()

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


class EasyMCP2221Backend:
    """Direct EasyMCP2221 backend with bounded HID reads and reconnect support.

    EasyMCP2221 exposes the MCP2221A's native 10-bit ADC. The public driver
    retains its CircuitPython-compatible 16-bit field, so values are expanded
    by exactly 64 at this boundary.
    """

    name = "easy"

    def __init__(
        self,
        *,
        reference_voltage: float = 3.3,
        device_index: int = 0,
        usb_serial: str | None = None,
        scan_serial: bool = False,
        open_timeout: float = 1.0,
        read_timeout_ms: int = 250,
        command_retries: int = 0,
        device_factory: DeviceFactory | None = None,
        not_ack_error: type[Exception] | None = None,
    ) -> None:
        self.reference_voltage = reference_voltage
        self.device_index = device_index
        self.usb_serial = usb_serial
        self.scan_serial = scan_serial
        self.open_timeout = open_timeout
        self.read_timeout_ms = read_timeout_ms
        self.command_retries = command_retries
        self._device_factory = device_factory
        self._not_ack_error = not_ack_error
        self._device: Any | None = None
        self._pin_functions: dict[int, str] = {}
        self._lock = threading.RLock()

    def _library(self) -> tuple[DeviceFactory, type[Exception]]:
        if self._device_factory is not None and self._not_ack_error is not None:
            return self._device_factory, self._not_ack_error
        try:
            import EasyMCP2221
        except (ImportError, RuntimeError, OSError) as error:
            raise MCP2221UnavailableError(
                "EasyMCP2221 backend unavailable; install EasyMCP2221 and hidapi, "
                "then check USB HID permissions"
            ) from error
        factory = self._device_factory or EasyMCP2221.Device
        not_ack = self._not_ack_error or EasyMCP2221.NotAckError
        return factory, not_ack

    def _open_device(self) -> Any:
        if self._device is not None:
            return self._device
        factory, _ = self._library()
        try:
            device = factory(
                devnum=self.device_index,
                usbserial=self.usb_serial,
                scan_serial=self.scan_serial,
                open_timeout=self.open_timeout,
                read_timeout=self.read_timeout_ms,
                cmd_retries=self.command_retries,
            )
            device.ADC_config(ref="VDD", vdd=self.reference_voltage)
            device.set_pin_function(gp1="ADC", gp2="ADC", gp3="ADC")
        except (ValueError, OSError, RuntimeError) as error:
            raise MCP2221UnavailableError(
                f"cannot open MCP2221A through EasyMCP2221: {error}"
            ) from error
        self._device = device
        self._pin_functions = {1: "ADC", 2: "ADC", 3: "ADC"}
        return device

    def _discard_device(self) -> None:
        device, self._device = self._device, None
        self._pin_functions.clear()
        handler = getattr(device, "hidhandler", None)
        if handler is not None:
            with suppress(Exception):
                handler.close()

    def _execute(
        self,
        operation: Callable[[Any], Any],
        *,
        operation_name: str,
        reconnect: bool,
    ) -> Any:
        attempts = 2 if reconnect else 1
        with self._lock:
            for attempt in range(attempts):
                try:
                    return operation(self._open_device())
                except ValueError:
                    raise
                except MCP2221Error:
                    raise
                except Exception as error:
                    self._discard_device()
                    if attempt + 1 == attempts:
                        raise MCP2221Error(
                            f"EasyMCP2221 {operation_name} failed: {error}"
                        ) from error
        raise MCP2221Error(f"EasyMCP2221 {operation_name} failed")

    def _set_pin_function(self, device: Any, pin: int, function: str, **kwargs: Any) -> None:
        if self._pin_functions.get(pin) == function and not kwargs:
            return
        device.set_pin_function(**{f"gp{pin}": function}, **kwargs)
        self._pin_functions[pin] = function

    def probe(self) -> None:
        def operation(device: Any) -> None:
            values = device.ADC_read()
            if len(values) != 3:
                raise RuntimeError("ADC_read returned an invalid channel count")

        self._execute(operation, operation_name="probe", reconnect=True)

    def read_adc_16bit(self, channel: int) -> int:
        def operation(device: Any) -> int:
            self._set_pin_function(device, channel, "ADC")
            values = device.ADC_read()
            value = int(values[channel - 1])
            if not 0 <= value <= 1023:
                raise RuntimeError(f"ADC_read returned invalid native value: {value}")
            return value * 64

        return int(self._execute(operation, operation_name="ADC read", reconnect=True))

    def read_gpio(self, pin: int) -> bool:
        def operation(device: Any) -> bool:
            self._set_pin_function(device, pin, "GPIO_IN")
            value = device.GPIO_read()[pin]
            if value is None:
                raise RuntimeError(f"GPIO_read returned no value for GP{pin}")
            return bool(value)

        return bool(self._execute(operation, operation_name="GPIO read", reconnect=True))

    def write_gpio(self, pin: int, value: bool) -> None:
        def operation(device: Any) -> None:
            self._set_pin_function(
                device,
                pin,
                "GPIO_OUT",
                **{f"out{pin}": bool(value)},
            )

        self._execute(operation, operation_name="GPIO write", reconnect=False)

    def scan_i2c(self) -> list[int]:
        _, not_ack_error = self._library()

        def operation(device: Any) -> list[int]:
            found: list[int] = []
            for address in range(0x08, 0x78):
                try:
                    device.I2C_read(address)
                except not_ack_error:
                    continue
                found.append(address)
            return found

        result = self._execute(operation, operation_name="I2C scan", reconnect=True)
        return [int(address) for address in result]

    def write_dac_16bit(self, value: int) -> None:
        raw_5bit = round(value * 31 / 65_535)

        def operation(device: Any) -> None:
            self._set_pin_function(device, 3, "DAC")
            device.DAC_config(ref="VDD", vdd=self.reference_voltage)
            device.DAC_write(raw_5bit)

        self._execute(operation, operation_name="DAC write", reconnect=False)
