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


def run(
    argv: Sequence[str] | None = None,
    *,
    driver_factory: DriverFactory = _factory,
    stdout: Any = sys.stdout,
    stderr: Any = sys.stderr,
) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = MCP2221Config(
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
        driver = driver_factory(config)

        if args.command == "health":
            health = driver.health()
            _write(health.to_dict(), stream=stdout)
            return 0 if health.ok else 1
        if args.command == "info":
            health = driver.health()
            _write(
                {"capabilities": driver.capabilities(), "devices": health.to_dict()["devices"]},
                stream=stdout,
            )
            return 0
        if args.command == "adc":
            reading = driver.read_adc(args.channel, args.samples, args.sample_delay)
            _write(reading.to_dict(), stream=stdout)
            return 0
        if args.command == "adc-all":
            readings = [reading.to_dict() for reading in driver.read_all_adc(args.samples)]
            _write(readings, stream=stdout)
            return 0
        if args.command == "gpio-read":
            _write({"pin": f"G{args.pin}", "value": driver.read_gpio(args.pin)}, stream=stdout)
            return 0
        if args.command == "gpio-write":
            if not args.confirm_output:
                raise ValueError("gpio-write requires --confirm-output")
            driver.write_gpio(args.pin, bool(args.value))
            _write({"pin": f"G{args.pin}", "value": bool(args.value)}, stream=stdout)
            return 0
        if args.command == "i2c-scan":
            addresses = driver.scan_i2c()
            addresses_hex = [f"0x{value:02x}" for value in addresses]
            _write(
                {"addresses": addresses, "addresses_hex": addresses_hex},
                stream=stdout,
            )
            return 0
        if args.command == "dac":
            if not args.confirm_output:
                raise ValueError("dac requires --confirm-output")
            raw_16bit = driver.write_dac(args.value)
            _write({"pin": "G3", "raw_5bit": args.value, "raw_16bit": raw_16bit}, stream=stdout)
            return 0
    except (MCP2221Error, ValueError) as error:
        _write({"ok": False, "error": str(error)}, stream=stderr)
        return 2
    return 2


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
