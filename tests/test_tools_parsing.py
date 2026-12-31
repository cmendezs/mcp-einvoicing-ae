"""Tests for parse_invoice_ae."""

from conftest import folder

from mcp_einvoicing_ae.tools.parsing import parse_invoice_ae
from mcp_einvoicing_ae.validators import schematron


def _standard_invoice() -> str:
    """The official billing example, from the operator's PINT AE folder."""
    examples = folder(schematron.BILLING_DIR_ENV) / "trn-invoice" / "example"
    return (examples / "Standard tax invoice.xml").read_text(encoding="utf-8")


async def test_parse_standard_invoice_succeeds() -> None:
    result = await parse_invoice_ae(xml_content=_standard_invoice())
    assert result["success"] is True
    assert result["invoice"]["invoice_number"]


async def test_parse_round_trips_ae_extensions() -> None:
    """AE-SC-3: document_uuid, profile_execution_id, and trade_license_number
    (both parties) must round-trip through parse, not be silently dropped."""
    result = await parse_invoice_ae(xml_content=_standard_invoice())
    assert result["success"] is True
    invoice = result["invoice"]
    assert invoice["document_uuid"]
    assert invoice["profile_execution_id"] == "00000000"
    assert invoice["seller"]["trade_license_number"]
    assert invoice["buyer"]["trade_license_number"]


async def test_parse_malformed_xml_reports_failure() -> None:
    result = await parse_invoice_ae(xml_content="<Invoice><unclosed></Invoice>")
    assert result["success"] is False
    assert "error" in result


async def test_parse_non_invoice_xml_reports_failure() -> None:
    result = await parse_invoice_ae(xml_content="<NotAnInvoice/>")
    assert result["success"] is False
    assert "error" in result
