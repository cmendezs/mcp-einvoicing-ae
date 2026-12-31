"""Tests for the Peppol AE TDD serializer (AE-LC-1).

The schema and Schematron checks need ``AE_TDD_ARTEFACTS_DIR`` and
``UBL_21_XSD_DIR`` and are skipped without them. All data here is made up.
"""

from __future__ import annotations

import json
from datetime import UTC, date, time
from decimal import Decimal
from typing import Any

import pytest
from conftest import invoice_data, require_rules, single_category
from lxml import etree
from mcp_einvoicing_core import DocumentGenerationError

from mcp_einvoicing_ae.models.tdd import (
    AETaxDataDocument,
    TDDParty,
    TDDReportedDocument,
    TDDReportedTransaction,
)
from mcp_einvoicing_ae.tdd_wire_format import AETDDSerializer
from mcp_einvoicing_ae.tools.generation import AEDocumentGenerator
from mcp_einvoicing_ae.tools.validation import AEDocumentValidator
from mcp_einvoicing_ae.validators import schematron

_SOURCE_INVOICE = (
    '<ubl:Invoice xmlns:ubl="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"/>'
)


def _tdd(**overrides: Any) -> AETaxDataDocument:
    document = TDDReportedDocument(
        customization_id="urn:peppol:pint:billing-1@ae-1",
        profile_id="urn:peppol:bis:billing",
        document_id="inv1",
        uuid="eca87285-6b30-4691-b4b7-f97da43c1760",
        issue_date=date(2025, 4, 13),
        issue_time=time(12, 34, 56),
        document_type_code="380",
        currency_code="AED",
        supplier_name="Example Seller LLC",
        customer_name="Example Buyer LLC",
        supplier_trn="100000000100003",
        customer_trn="100000000200003",
        tax_amount=Decimal("50.00"),
        tax_exclusive_amount=Decimal("1000.00"),
    )
    data: dict[str, Any] = {
        "issue_date": date(2025, 4, 14),
        "issue_time": time(12, 0, 0, tzinfo=UTC),
        "reporter_role": "01",
        "reporting_party": TDDParty(endpoint_id="dummy-sender", endpoint_scheme="0235"),
        "receiving_party": TDDParty(endpoint_id="dummy-receiver", endpoint_scheme="0242"),
        "reporters_representative_id": "dummy-representative",
        "reported_transactions": [
            TDDReportedTransaction(
                transport_header_id="cf510157-2967-460b-806a-a6e63b052164",
                reported_document=document,
                source_document_xml=_SOURCE_INVOICE,
            )
        ],
    }
    data.update(overrides)
    return AETaxDataDocument(**data)


def test_element_order_and_namespace() -> None:
    root = etree.fromstring(AETDDSerializer().serialize(_tdd()))
    assert root.tag == "{urn:peppol:schema:taxdata:1.0}TaxData"
    names = [etree.QName(c).localname for c in root]
    assert names == [
        "CustomizationID",
        "ProfileID",
        "IssueDate",
        "IssueTime",
        "DocumentTypeCode",
        "DocumentScope",
        "ReporterRole",
        "ReportingParty",
        "ReceivingParty",
        "ReportersRepresentative",
        "ReportedTransaction",
    ]


def test_issue_time_carries_z_for_utc() -> None:
    root = etree.fromstring(AETDDSerializer().serialize(_tdd()))
    ns = {"cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"}
    assert root.findtext("cbc:IssueTime", namespaces=ns) == "12:00:00Z"


def test_naive_issue_time_is_rejected() -> None:
    with pytest.raises(DocumentGenerationError, match="ibr-tdd-05"):
        AETDDSerializer().serialize(_tdd(issue_time=time(12, 0, 0)))


def test_representative_is_mandatory() -> None:
    with pytest.raises(ValueError, match="reporters_representative_id"):
        _tdd(reporters_representative_id=None)


def test_receiver_scheme_must_be_spis() -> None:
    with pytest.raises(ValueError, match="ibr-tdd-17"):
        _tdd(receiving_party=TDDParty(endpoint_id="x", endpoint_scheme="0235"))


def test_exactly_one_transaction_required() -> None:
    with pytest.raises(DocumentGenerationError, match="ibr-tdd-09"):
        AETDDSerializer().serialize(_tdd(reported_transactions=[]))


def test_missing_source_document_listed() -> None:
    tx = _tdd().reported_transactions[0].model_copy(update={"source_document_xml": None})
    with pytest.raises(DocumentGenerationError, match="ibr-tdd-23"):
        AETDDSerializer().serialize(_tdd(reported_transactions=[tx]))


def test_missing_amounts_listed() -> None:
    doc = _tdd().reported_transactions[0].reported_document
    assert doc is not None
    tx = TDDReportedTransaction(
        reported_document=doc.model_copy(update={"tax_amount": None, "uuid": None}),
        source_document_xml=_SOURCE_INVOICE,
    )
    with pytest.raises(DocumentGenerationError) as exc:
        AETDDSerializer().serialize(_tdd(reported_transactions=[tx]))
    assert "tax_amount" in str(exc.value) and "uuid" in str(exc.value)


def test_malformed_source_document_rejected() -> None:
    tx = _tdd().reported_transactions[0].model_copy(update={"source_document_xml": "<a>"})
    with pytest.raises(DocumentGenerationError, match="well-formed"):
        AETDDSerializer().serialize(_tdd(reported_transactions=[tx]))


@pytest.mark.asyncio
async def test_generate_tdd_ae_tool_round_trip() -> None:
    payload = json.loads(_tdd().model_dump_json())
    result = await AEDocumentGenerator().generate_tdd_ae(payload)
    assert result["customization_id"] == "urn:peppol:taxdata:ae-1"
    assert result["profile_id"] == "urn:peppol:taxreporting"
    assert "<pxs:TaxData" in str(result["xml"])


def _export_data() -> dict[str, Any]:
    data = single_category("Z", "0")
    data.update({"profile_execution_id": "00000001"})
    data["buyer"] = {
        "name": "Example Import Pty",
        "address": {
            "line_one": "1 Test Road",
            "city": "Perth",
            "region": "WA",
            "country_code": "AU",
        },
        "electronic_address": "51824753556",
        "electronic_address_scheme": "0151",
        "legal_registration_id": "AB-1",
    }
    data["delivery_address"] = dict(data["buyer"]["address"])
    data["delivery_terms"] = "CIF"
    return data


_REPORTED: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "standard": ({}, invoice_data()),
    "credit_note": (
        {"document_type_code": "381"},
        invoice_data(
            invoice_type_code="381",
            credit_note_reason_code="DL8.61.1.A",
            preceding_invoice_reference="AE-T-0",
        ),
    ),
    "tin_only_seller": ({"supplier_trn": None, "supplier_tin": "1000000003"}, invoice_data()),
    "trn_and_tin": ({"supplier_tin": "1000000001"}, invoice_data()),
    "out_of_scope_no_registration": (
        {"document_type_code": "480", "supplier_trn": None, "tax_amount": Decimal("0")},
        invoice_data(),
    ),
    "export_without_buyer": (
        {"customer_name": None, "customer_trn": None, "tax_amount": Decimal("0")},
        _export_data(),
    ),
    "foreign_currency": (
        {
            "currency_code": "USD",
            "tax_currency_code": "AED",
            "tax_amount_in_tax_currency": Decimal("183.63"),
        },
        invoice_data(),
    ),
}


@pytest.mark.parametrize("name", _REPORTED)
async def test_generated_tdd_passes_the_official_schema_and_rules(name: str) -> None:
    require_rules(schematron.TDD_DIR_ENV, schematron.UBL_DIR_ENV)
    changes, data = _REPORTED[name]
    invoice = await AEDocumentGenerator().generate_invoice_ae(invoice_data=data)
    tx = _tdd().reported_transactions[0]
    assert tx.reported_document is not None
    reported = tx.reported_document.model_copy(update=changes)
    tdd = _tdd(
        reported_transactions=[
            tx.model_copy(
                update={
                    "reported_document": reported,
                    "source_document_xml": str(invoice["xml"]).split("?>", 1)[-1],
                }
            )
        ]
    )
    xml = AETDDSerializer().serialize(tdd).decode()
    result = await AEDocumentValidator().validate_tdd_ae(xml=xml)
    assert result["errors"] == []
    assert result["valid"] is True


@pytest.mark.parametrize("field", ["supplier_name", "customer_name"])
def test_party_names_are_mandatory(field: str) -> None:
    tx = _tdd().reported_transactions[0]
    assert tx.reported_document is not None
    doc = tx.reported_document.model_copy(update={field: None})
    with pytest.raises(DocumentGenerationError, match=field):
        AETDDSerializer().serialize(
            _tdd(reported_transactions=[tx.model_copy(update={"reported_document": doc})])
        )


async def test_unknown_tdd_field_is_refused() -> None:
    payload = json.loads(_tdd().model_dump_json())
    payload["reported_transactions"][0]["reported_document"]["supplier_vat"] = "x"
    with pytest.raises(DocumentGenerationError, match="supplier_vat"):
        await AEDocumentGenerator().generate_tdd_ae(payload)
