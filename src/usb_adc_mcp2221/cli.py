"""JSON command-line interface for MCP2221A diagnostics and I/O."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from typing import Any

from .driver import MCP2221, MCP2221Config
from .errors import MCP2221Error

DriverFactory = Callable[[MCP2221Config], MCP2221]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="usb-adc-mcp2221",
        description="MCP2221A USB GPIO/ADC/I2C diagnostics for OqlOS",
    )
    parser.add_argument("--reference-voltage", type=float, default=3.3)
    parser.add_argument("--reset-delay", type=float, default=0.5)
    parser.add_argument("--backend", choices=("easy", "blinka"), default="easy")
    parser.add_argument("--device-index", type=int, default=0)
    parser.add_argument("--usb-serial")
    parser.add_argument("--scan-serial", action="store_true")
    parser.add_argument("--open-timeout", type=float, default=1.0)
    parser.add_argument("--read-timeout-ms", type=int, default=250)
    parser.add_argument("--command-retries", type=int, default=0)
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("info", help="show capabilities and detected devices")
    commands.add_parser("health", help="check whether the USB device is detected")

    adc = commands.add_parser("adc", help="read one ADC channel")
    adc.add_argument("channel", type=int, choices=(1, 2, 3))
    adc.add_argument("--samples", type=int, default=1)
    adc.add_argument("--sample-delay", type=float, default=0.0)

    adc_all = commands.add_parser("adc-all", help="read ADC channels G1-G3")
    adc_all.add_argument("--samples", type=int, default=1)

    gpio_read = commands.add_parser("gpio-read", help="read GPIO G0-G3")
    gpio_read.add_argument("pin", type=int, choices=(0, 1, 2, 3))

    gpio_write = commands.add_parser("gpio-write", help="write GPIO G0-G3")
    gpio_write.add_argument("pin", type=int, choices=(0, 1, 2, 3))
    gpio_write.add_argument("value", type=int, choices=(0, 1))
    gpio_write.add_argument(
        "--confirm-output",
        action="store_true",
        help="confirm that the connected circuit is safe for an output change",
    )

    commands.add_parser("i2c-scan", help="scan the STEMMA QT / Qwiic I2C bus")

    dac = commands.add_parser("dac", help="write the shared 5-bit DAC on G3")
    dac.add_argument("value", type=int, choices=range(32), metavar="0..31")
    dac.add_argument(
        "--confirm-output",
        action="store_true",
        help="confirm that G3 and the connected circuit are safe for DAC output",
    )
    return parser


def _factory(config: MCP2221Config) -> MCP2221:
    return MCP2221(config=config)


def _write(payload: Any, *, stream: Any = sys.stdout) -> None:
    json.dump(payload, stream, ensure_ascii=False, indent=2, sort_keys=True)
    stream.write("\n")


def _config_from_args(args: argparse.Namespace) -> MCP2221Config:
    return MCP2221Config(
        reference_voltage=args.reference_voltage,
        reset_delay=args.reset_delay,
        backend=args.backend,
        device_index=args.device_index,
        usb_serial=args.usb_serial,
        scan_serial=args.scan_serial,
        open_timeout=args.open_timeout,
        read_timeout_ms=args.read_timeout_ms,
        command_retries=args.command_retries,
    )


def _health_command(driver: MCP2221, _args: argparse.Namespace) -> tuple[Any, int]:
    health = driver.health()
    return health.to_dict(), 0 if health.ok else 1


def _info_command(driver: MCP2221, _args: argparse.Namespace) -> tuple[Any, int]:
    health = driver.health()
    return {"capabilities": driver.capabilities(), "devices": health.to_dict()["devices"]}, 0


def _adc_command(driver: MCP2221, args: argparse.Namespace) -> tuple[Any, int]:
    return driver.read_adc(args.channel, args.samples, args.sample_delay).to_dict(), 0


def _adc_all_command(driver: MCP2221, args: argparse.Namespace) -> tuple[Any, int]:
    return [reading.to_dict() for reading in driver.read_all_adc(args.samples)], 0


def _gpio_read_command(driver: MCP2221, args: argparse.Namespace) -> tuple[Any, int]:
    return {"pin": f"G{args.pin}", "value": driver.read_gpio(args.pin)}, 0


def _require_output_confirmation(args: argparse.Namespace, command: str) -> None:
    if not args.confirm_output:
        raise ValueError(f"{command} requires --confirm-output")


def _gpio_write_command(driver: MCP2221, args: argparse.Namespace) -> tuple[Any, int]:
    _require_output_confirmation(args, "gpio-write")
    value = bool(args.value)
    driver.write_gpio(args.pin, value)
    return {"pin": f"G{args.pin}", "value": value}, 0


def _i2c_scan_command(driver: MCP2221, _args: argparse.Namespace) -> tuple[Any, int]:
    addresses = driver.scan_i2c()
    return {"addresses": addresses, "addresses_hex": [f"0x{value:02x}" for value in addresses]}, 0


def _dac_command(driver: MCP2221, args: argparse.Namespace) -> tuple[Any, int]:
    _require_output_confirmation(args, "dac")
    raw_16bit = driver.write_dac(args.value)
    return {"pin": "G3", "raw_5bit": args.value, "raw_16bit": raw_16bit}, 0


_COMMAND_HANDLERS: dict[str, Callable[[MCP2221, argparse.Namespace], tuple[Any, int]]] = {
    "health": _health_command,
    "info": _info_command,
    "adc": _adc_command,
    "adc-all": _adc_all_command,
    "gpio-read": _gpio_read_command,
    "gpio-write": _gpio_write_command,
    "i2c-scan": _i2c_scan_command,
    "dac": _dac_command,
}


def _execute_command(driver: MCP2221, args: argparse.Namespace) -> tuple[Any, int]:
    handler = _COMMAND_HANDLERS.get(args.command)
    if handler is None:
        raise ValueError(f"unsupported command: {args.command}")
    return handler(driver, args)


def run(
    argv: Sequence[str] | None = None,
    *,
    driver_factory: DriverFactory = _factory,
    stdout: Any = sys.stdout,
    stderr: Any = sys.stderr,
) -> int:
    args = build_parser().parse_args(argv)
    try:
        driver = driver_factory(_config_from_args(args))
        payload, exit_code = _execute_command(driver, args)
        _write(payload, stream=stdout)
        return exit_code
    except (MCP2221Error, ValueError) as error:
        _write({"ok": False, "error": str(error)}, stream=stderr)
        return 2


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
