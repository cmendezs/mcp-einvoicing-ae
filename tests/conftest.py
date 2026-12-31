"""Shared pytest fixtures.

The PINT AE and TDD rule files are not part of this repository. Tests that need
them read the folders named by the same environment variables as the package
(``AE_PINT_BILLING_ARTEFACTS_DIR``, ``AE_PINT_SELFBILLING_ARTEFACTS_DIR``,
``AE_TDD_ARTEFACTS_DIR``, ``UBL_21_XSD_DIR``) and are skipped when unset.
``UBL_21_XSD_DIR`` also enables the UBL schema order checks when it holds
``maindoc/``. All invoice data here is made up.
"""

from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

import pytest

from mcp_einvoicing_ae.validators import schematron


def folder(env: str) -> Path:
    value = os.environ.get(env, "")
    if not value or not Path(value).is_dir():
        pytest.skip(f"{env} is not set")
    return Path(value)


def require_rules(*envs: str) -> None:
    pytest.importorskip("saxonche")
    for env in envs:
        folder(env)


def require_pint_rules() -> None:
    require_rules(schematron.BILLING_DIR_ENV, schematron.SELFBILLING_DIR_ENV)


def _address(city: str, emirate: str) -> dict[str, Any]:
    return {"line_one": "Test Street 1", "city": city, "region": emirate, "country_code": "AE"}


_INVOICE: dict[str, Any] = {
    "invoice_number": "AE-T-1",
    "invoice_date": "2026-12-01",
    "due_date": "2026-12-31",
    "document_uuid": "0b7e2a44-5a51-4f3e-9a0c-2f7f2b1f6c11",
    "profile_execution_id": "00000000",
    "seller": {
        "name": "Example Seller LLC",
        "address": _address("Sharjah", "SHJ"),
        "vat_id": "100000000100003",
        "legal_registration_id": "TL-0001",
        "legal_registration_type": "TL",
        "legal_registration_authority": "Example Licensing Authority",
    },
    "buyer": {
        "name": "Example Buyer LLC",
        "address": _address("Dubai", "DXB"),
        "vat_id": "100000000200003",
        "trade_license_number": "TL-0002",
        "legal_registration_authority": "Example Licensing Authority",
    },
    "payment_means": {"type_code": "30", "iban": "AE070331234567890123456"},
    "line_items": [
        {
            "line_id": "1",
            "name": "Widget",
            "description": "A widget",
            "quantity": "10",
            "unit_code": "H87",
            "unit_price": "100",
            "line_net_amount": "1000",
            "tax_category": "S",
            "tax_rate": "5.00",
        }
    ],
    "sum_of_line_net_amounts": "1000",
    "tax_exclusive_amount": "1000",
    "tax_total": "50",
    "tax_inclusive_amount": "1050",
    "amount_due": "1050",
    "tax_lines": [{"category": "S", "rate": "5", "taxable_amount": "1000", "tax_amount": "50"}],
}


def invoice_data(**changes: Any) -> dict[str, Any]:
    """A complete standard rated invoice, with top level *changes*."""
    data = copy.deepcopy(_INVOICE)
    data.update(changes)
    return data


def single_category(category: str, rate: str, **line: Any) -> dict[str, Any]:
    """An invoice with one line in *category* and no VAT charged."""
    data = invoice_data(tax_total="0", tax_inclusive_amount="1000", amount_due="1000")
    data["line_items"][0].update({"tax_category": category, "tax_rate": rate, **line})
    data["tax_lines"] = [
        {"category": category, "rate": rate, "taxable_amount": "1000", "tax_amount": "0"}
    ]
    return data
