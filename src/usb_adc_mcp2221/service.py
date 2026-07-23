"""Read-only HTTP adapter intended for local OqlOS integration."""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any, TypeVar

from .driver import MCP2221, MCP2221Config
from .errors import MCP2221Error

T = TypeVar("T")


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def create_app(driver: MCP2221 | None = None) -> Any:
    try:
        from fastapi import FastAPI, HTTPException, Query
    except ImportError as error:
        raise RuntimeError("install the API dependencies with: pip install '.[api]'") from error

    device = driver or MCP2221(MCP2221Config(
        reference_voltage=float(os.getenv("MCP2221_REFERENCE_VOLTAGE", "3.3")),
        reset_delay=float(os.getenv("MCP2221_RESET_DELAY", "0.5")),
        backend=os.getenv("MCP2221_BACKEND", "easy"),
        device_index=int(os.getenv("MCP2221_DEVICE_INDEX", "0")),
        usb_serial=os.getenv("MCP2221_USB_SERIAL") or None,
        scan_serial=_env_bool("MCP2221_SCAN_SERIAL"),
        open_timeout=float(os.getenv("MCP2221_OPEN_TIMEOUT", "1.0")),
        read_timeout_ms=int(os.getenv("MCP2221_READ_TIMEOUT_MS", "250")),
        command_retries=int(os.getenv("MCP2221_COMMAND_RETRIES", "0")),
    ))
    app = FastAPI(
        title="OqlOS MCP2221A Adapter",
        version="0.2.0",
        description="Read-only ADC, I2C and device discovery API",
    )

    def execute(operation: Callable[[], T]) -> T:
        try:
            return operation()
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        except MCP2221Error as error:
            raise HTTPException(status_code=503, detail=str(error)) from error

    @app.get("/health")
    def health() -> dict[str, Any]:
        return device.health().to_dict()

    @app.get("/api/v1/device")
    def device_info() -> dict[str, Any]:
        health_status = device.health().to_dict()
        return {"capabilities": device.capabilities(), "devices": health_status["devices"]}

    @app.get("/api/v1/adc")
    def adc_all(samples: int = Query(1, ge=1, le=10_000)) -> list[dict[str, Any]]:
        return execute(lambda: [reading.to_dict() for reading in device.read_all_adc(samples)])

    @app.get("/api/v1/adc/{channel}")
    def adc_channel(
        channel: int,
        samples: int = Query(1, ge=1, le=10_000),
        sample_delay: float = Query(0.0, ge=0.0, le=10.0),
    ) -> dict[str, Any]:
        return execute(lambda: device.read_adc(channel, samples, sample_delay).to_dict())

    @app.get("/api/v1/i2c/scan")
    def i2c_scan() -> dict[str, Any]:
        def scan() -> dict[str, Any]:
            addresses = device.scan_i2c()
            return {
                "addresses": addresses,
                "addresses_hex": [f"0x{address:02x}" for address in addresses],
            }

        return execute(scan)

    return app


def main() -> None:
    try:
        import uvicorn
    except ImportError as error:
        raise RuntimeError("install the API dependencies with: pip install '.[api]'") from error
    uvicorn.run(
        create_app(),
        host=os.getenv("MCP2221_API_HOST", "127.0.0.1"),
        port=int(os.getenv("MCP2221_API_PORT", "8212")),
    )
