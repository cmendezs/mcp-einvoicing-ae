"""PINT AE UBL 2.1 invoice parsing tool (see ``wire_formats.AEUBLParser``)."""

from __future__ import annotations

from typing import Annotated

from lxml import etree

from mcp_einvoicing_ae.wire_formats import AEUBLParser


async def parse_invoice_ae(
    xml_content: Annotated[str, "Raw PINT AE UBL 2.1 XML invoice content"],
) -> dict[str, object]:
    """Parse a PINT AE UBL 2.1 invoice or credit note into a structured dict.

    Reads the fields this package models and re-checks them as an ``AEInvoice``.
    Elements outside that set are not returned; use ``validate_invoice_ae`` for
    conformance.

    Returns ``{"success": true, "invoice": {...}}`` or
    ``{"success": false, "error": "..."}``.
    """
    try:
        invoice = AEUBLParser().parse(xml_content.encode("utf-8"))
    except etree.XMLSyntaxError as exc:
        return {"success": False, "error": f"XML parse error: {exc}"}
    except Exception as exc:  # parse and validation errors are reported, not raised
        return {"success": False, "error": f"{type(exc).__name__}: {exc}"}
    return {"success": True, "invoice": invoice.model_dump(mode="json")}
