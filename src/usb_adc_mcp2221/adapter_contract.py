"""Firmware/API metadata and unavailable-adapter fixture contract for MCP2221 (INV-03)."""

from __future__ import annotations

from typing import Any

ADAPTER_CONTRACT_SCHEMA = "oqlos.usb-adc-mcp2221.adapter-contract/v1"


def inspect_mcp2221_adapter(
    *,
    source: str,
    firmware_version: str | None,
    api_version: str,
    adapter_available: bool,
    integration_evidence_present: bool = False,
) -> dict[str, Any]:
    """Report firmware/API versions and fail closed when adapter or integration evidence is absent."""
    if not source.strip() or not api_version.strip():
        raise ValueError("source and api_version must be non-empty")

    if not adapter_available:
        return {
            "schema": ADAPTER_CONTRACT_SCHEMA,
            "owner": "github:oqlos/usb-adc-mcp2221",
            "source": source.strip(),
            "firmware_version": firmware_version or "unknown",
            "api_version": api_version.strip(),
            "status": "UNAVAILABLE_ADAPTER",
            "offer_evidence_eligible": bool(integration_evidence_present),
            "deployment_verified": False,
        }

    return {
        "schema": ADAPTER_CONTRACT_SCHEMA,
        "owner": "github:oqlos/usb-adc-mcp2221",
        "source": source.strip(),
        "firmware_version": firmware_version or "unknown",
        "api_version": api_version.strip(),
        "status": "AVAILABLE" if integration_evidence_present else "MISSING_INTEGRATION_EVIDENCE",
        "offer_evidence_eligible": bool(integration_evidence_present),
        "deployment_verified": False,
    }
