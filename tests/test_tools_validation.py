"""Validation tool: official rules from the operator's folders."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import folder, invoice_data, require_pint_rules, require_rules

from mcp_einvoicing_ae.tools.generation import AEDocumentGenerator
from mcp_einvoicing_ae.tools.validation import AEDocumentValidator
from mcp_einvoicing_ae.validators import schematron

_validator = AEDocumentValidator()
_generator = AEDocumentGenerator()


async def _xml(variant: str = "billing") -> str:
    result = await _generator.generate_invoice_ae(invoice_data=invoice_data(), variant=variant)  # type: ignore[arg-type]
    return str(result["xml"])


@pytest.mark.parametrize("variant", ["billing", "selfbilling"])
async def test_missing_folder_is_never_a_pass(
    variant: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(schematron.BILLING_DIR_ENV, raising=False)
    monkeypatch.delenv(schematron.SELFBILLING_DIR_ENV, raising=False)
    result = await _validator.validate_invoice_ae(xml=await _xml(variant))
    assert result["valid"] is False
    assert result["engine"] == "unavailable"
    assert result["variant"] == variant
    assert any("AE-VALIDATION-UNAVAILABLE" in e for e in result["errors"])  # type: ignore[union-attr]


@pytest.mark.parametrize("xml", ["not xml", "<a/>"])
async def test_non_invoice_input_is_invalid(xml: str) -> None:
    result = await _validator.validate_invoice_ae(xml=xml)
    assert result["valid"] is False


async def test_tdd_missing_folder_is_never_a_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(schematron.TDD_DIR_ENV, raising=False)
    result = await _validator.validate_tdd_ae(
        xml='<TaxData xmlns="urn:peppol:schema:taxdata:1.0"/>'
    )
    assert result["valid"] is False
    assert result["engine"] == "unavailable"


@pytest.mark.parametrize("variant", ["billing", "selfbilling"])
async def test_generated_invoice_passes_the_official_rules(variant: str) -> None:
    require_pint_rules()
    result = await _validator.validate_invoice_ae(xml=await _xml(variant))
    assert result["errors"] == []
    assert result["valid"] is True


async def test_broken_invoice_is_reported() -> None:
    require_pint_rules()
    xml = (await _xml()).replace(">1050.00</cbc:PayableAmount>", ">1.00</cbc:PayableAmount>")
    result = await _validator.validate_invoice_ae(xml=xml)
    assert result["valid"] is False
    assert any(e.startswith("ibr-co-16") for e in result["errors"])  # type: ignore[union-attr]


_SAMPLE_ENVS = (schematron.BILLING_DIR_ENV, schematron.SELFBILLING_DIR_ENV)


def _samples(env: str) -> list[Path]:
    return sorted(folder(env).glob("trn-*/example/*.xml"))


@pytest.mark.parametrize("env", _SAMPLE_ENVS)
async def test_official_samples_pass(env: str) -> None:
    require_rules(env)
    samples = _samples(env)
    assert samples
    for sample in samples:
        result = await _validator.validate_invoice_ae(xml=sample.read_text(encoding="utf-8"))
        assert result["valid"] is True, (sample.name, result["errors"])


async def test_official_tdd_samples_pass() -> None:
    require_rules(schematron.TDD_DIR_ENV, schematron.UBL_DIR_ENV)
    samples = sorted(folder(schematron.TDD_DIR_ENV).glob("trn-tdd/example/*.xml"))
    assert samples
    for sample in samples:
        result = await _validator.validate_tdd_ae(xml=sample.read_text(encoding="utf-8"))
        assert result["valid"] is True, (sample.name, result["errors"])
