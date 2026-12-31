"""PINT AE scenarios generated from plain input, and the official sample round trip."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from conftest import folder, invoice_data, require_pint_rules, single_category
from lxml import etree
from mcp_einvoicing_core import DocumentGenerationError

from mcp_einvoicing_ae.models.invoice import AEInvoice
from mcp_einvoicing_ae.tools.generation import AEDocumentGenerator
from mcp_einvoicing_ae.tools.parsing import parse_invoice_ae
from mcp_einvoicing_ae.tools.validation import AEDocumentValidator
from mcp_einvoicing_ae.validators import schematron
from mcp_einvoicing_ae.wire_formats import AEUBLParser, AEUBLSerializer

_generator = AEDocumentGenerator()
_validator = AEDocumentValidator()


def _credit_note() -> dict[str, Any]:
    return invoice_data(
        invoice_type_code="381",
        credit_note_reason_code="DL8.61.1.A",
        preceding_invoice_reference="AE-T-0",
    )


def _reverse_charge() -> dict[str, Any]:
    data = single_category("AE", "5", goods_type_code="DL8.48.3.1")
    data["line_items"][0].update(
        {"standard_article_id": "4006381333931", "standard_article_id_scheme": "0160"}
    )
    return data


def _allowances() -> dict[str, Any]:
    data = invoice_data(
        allowances_charges=[
            {
                "is_charge": False,
                "amount": "100",
                "reason_code": "95",
                "reason": "Discount",
                "tax_category": "S",
                "tax_rate": "5",
            }
        ],
        allowances_total="100",
        tax_exclusive_amount="900",
        tax_total="45",
        tax_inclusive_amount="945",
        amount_due="945",
        tax_lines=[{"category": "S", "rate": "5", "taxable_amount": "900", "tax_amount": "45"}],
    )
    data["line_items"][0].update(
        {
            "gross_unit_price": "110",
            "line_allowances": [
                {"is_charge": False, "amount": "10", "reason_code": "95", "reason": "Discount"},
                {"is_charge": True, "amount": "10", "reason_code": "AAC", "reason": "Fitting"},
            ],
            "item_type": "G",
            "classifications": [{"code": "84713000", "list_id": "HS"}],
            "service_accounting_code": "998314",
        }
    )
    return data


def _export() -> dict[str, Any]:
    data = single_category("Z", "0")
    data.update(
        {
            "profile_execution_id": "00000001",
            "currency_code": "USD",
            "vat_accounting_currency_code": "AED",
            "tax_total_in_accounting_currency": "0",
            "exchange_rate": "3.6725",
            "aed_total_incl_vat": "3672.50",
            "buyer": {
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
            },
            "delivery_address": {
                "line_one": "2 Dock Road",
                "city": "Perth",
                "region": "WA",
                "country_code": "AU",
            },
            "delivery_terms": "CIF",
        }
    )
    return data


def _exempt() -> dict[str, Any]:
    data = single_category("E", "0", exemption_reason_code="DL8.46.4")
    data["invoice_type_code"] = "380"
    data["line_items"].append(
        {**invoice_data()["line_items"][0], "line_id": "2"},
    )
    data.update(
        {
            "sum_of_line_net_amounts": "2000",
            "tax_exclusive_amount": "2000",
            "tax_total": "50",
            "tax_inclusive_amount": "2050",
            "amount_due": "2050",
        }
    )
    data["tax_lines"].append(invoice_data()["tax_lines"][0])
    return data


def _tin_seller() -> dict[str, Any]:
    data = invoice_data()
    data["seller"]["vat_id"] = None
    data["seller"]["tin"] = "1000000003"
    data["invoice_type_code"] = "480"
    data["line_items"][0].update({"tax_category": "O", "tax_rate": "0"})
    data["tax_lines"][0].update({"category": "O", "rate": "0", "tax_amount": "0"})
    data.update({"tax_total": "0", "tax_inclusive_amount": "1000", "amount_due": "1000"})
    return data


SCENARIOS = {
    "standard": invoice_data,
    "credit_note": _credit_note,
    "allowances": _allowances,
    "reverse_charge": _reverse_charge,
    "export_usd": _export,
    "exempt_and_standard": _exempt,
    "seller_without_vat": _tin_seller,
    "agent_and_free_zone": lambda: invoice_data(
        profile_execution_id="10000100",
        principal_id="100000000300003",
        beneficiary_id="100000000400003",
    ),
}


@pytest.mark.parametrize("name", SCENARIOS)
async def test_generated_scenario_passes_the_official_rules(name: str) -> None:
    require_pint_rules()
    result = await _generator.generate_invoice_ae(invoice_data=SCENARIOS[name]())
    report = await _validator.validate_invoice_ae(xml=str(result["xml"]))
    assert report["errors"] == []


@pytest.mark.parametrize("name", SCENARIOS)
def test_round_trip_is_stable(name: str) -> None:
    first = AEUBLSerializer().serialize(AEInvoice.model_validate(SCENARIOS[name]()))
    assert AEUBLSerializer().serialize(AEUBLParser().parse(first)) == first


@pytest.mark.parametrize("name", SCENARIOS)
def test_generated_xml_follows_the_ubl_schema(name: str) -> None:
    maindoc = folder(schematron.UBL_DIR_ENV) / "maindoc"
    if not maindoc.is_dir():
        pytest.skip("UBL_21_XSD_DIR has no maindoc folder")
    root = etree.fromstring(
        AEUBLSerializer().serialize(AEInvoice.model_validate(SCENARIOS[name]()))
    )
    kind = etree.QName(root).localname
    schema = etree.XMLSchema(etree.parse(str(maindoc / f"UBL-{kind}-2.1.xsd")))
    schema.assertValid(root)


@pytest.mark.parametrize("env", [schematron.BILLING_DIR_ENV, schematron.SELFBILLING_DIR_ENV])
async def test_official_samples_survive_parse_and_rebuild(env: str) -> None:
    require_pint_rules()
    samples: list[Path] = sorted(folder(env).glob("trn-*/example/*.xml"))
    assert samples
    for sample in samples:
        rebuilt = AEUBLSerializer().serialize(AEUBLParser().parse(sample.read_bytes()))
        report = await _validator.validate_invoice_ae(xml=rebuilt.decode())
        assert report["errors"] == [], sample.name


async def test_party_identifiers_and_legal_registration_are_written_and_read() -> None:
    data = invoice_data()
    data["seller"]["identifiers"] = [{"id": "S-1", "scheme_id": "0088", "scheme_name": "n"}]
    data["buyer"]["identifiers"] = [{"id": "B-1"}]
    xml = str((await _generator.generate_invoice_ae(invoice_data=data))["xml"])
    assert '<cbc:ID schemeID="0088" schemeName="n">S-1</cbc:ID>' in xml
    assert (
        '<cbc:CompanyID schemeAgencyID="TL" schemeAgencyName="Example Licensing Authority">'
        "TL-0001</cbc:CompanyID>"
    ) in xml
    parsed = (await parse_invoice_ae(xml))["invoice"]
    assert parsed["seller"]["identifiers"][0]["id"] == "S-1"  # type: ignore[index]
    assert parsed["buyer"]["identifiers"][0]["id"] == "B-1"  # type: ignore[index]
    assert parsed["seller"]["legal_registration_id"] == "TL-0001"  # type: ignore[index]
    assert parsed["buyer"]["trade_license_number"] == "TL-0002"  # type: ignore[index]


@pytest.mark.parametrize(
    "change",
    [
        {"line_charges": []},
        {"invoice_type_code_name": "x"},
        {"credit_note_reason_code": "VD"},
        {"currency_code": "USD"},
    ],
)
async def test_input_that_cannot_be_written_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(DocumentGenerationError):
        await _generator.generate_invoice_ae(invoice_data=invoice_data(**change))


async def test_line_allowance_with_another_category_is_refused() -> None:
    data = invoice_data()
    data["line_items"][0]["line_allowances"] = [
        {"is_charge": False, "amount": "1", "tax_category": "Z", "tax_rate": "0"}
    ]
    with pytest.raises(DocumentGenerationError, match="its line"):
        await _generator.generate_invoice_ae(invoice_data=data)


def test_omitted_postcode_is_not_written() -> None:
    xml = AEUBLSerializer().serialize(AEInvoice.model_validate(invoice_data()))
    assert b"PostalZone" not in xml
    assert b"<cbc:TaxExemptionReason/>" not in xml
