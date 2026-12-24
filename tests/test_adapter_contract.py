"""Tests for INV-03 MCP2221 unavailable adapter and offer evidence boundary."""

from usb_adc_mcp2221.adapter_contract import inspect_mcp2221_adapter


def test_unavailable_adapter_never_reports_pass_and_tracks_versions():
    res = inspect_mcp2221_adapter(
        source="fixture:mcp2221-98294f3",
        firmware_version=None,
        api_version="v1",
        adapter_available=False,
        integration_evidence_present=False,
    )
    assert res["owner"] == "github:oqlos/usb-adc-mcp2221"
    assert res["firmware_version"] == "unknown"
    assert res["status"] == "UNAVAILABLE_ADAPTER"
    assert res["offer_evidence_eligible"] is False
    assert res["deployment_verified"] is False


def test_offer_domain_requires_integration_evidence():
    no_ev = inspect_mcp2221_adapter(
        source="fixture:mcp2221-98294f3",
        firmware_version="1.0",
        api_version="v1",
        adapter_available=True,
        integration_evidence_present=False,
    )
    assert no_ev["status"] == "MISSING_INTEGRATION_EVIDENCE"
    assert no_ev["offer_evidence_eligible"] is False

    with_ev = inspect_mcp2221_adapter(
        source="fixture:mcp2221-98294f3",
        firmware_version="1.0",
        api_version="v1",
        adapter_available=True,
        integration_evidence_present=True,
    )
    assert with_ev["status"] == "AVAILABLE"
    assert with_ev["offer_evidence_eligible"] is True
