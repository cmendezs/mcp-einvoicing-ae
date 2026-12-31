"""Tests for AEParty — TRN validation and Peppol participant ID derivation.

TRN values are those of
the official PINT AE "Standard tax invoice" example.
"""

import pytest
from conftest import invoice_data
from mcp_einvoicing_core.en16931 import EN16931Address
from pydantic import ValidationError

from mcp_einvoicing_ae.models.invoice import AEInvoice
from mcp_einvoicing_ae.models.party import AEParty

_ADDRESS = EN16931Address(
    line_one="Street Name", city="Sharjah", postcode="00000", country_code="AE"
)


def test_valid_trn_accepted() -> None:
    party = AEParty(name="Party Trade Name", address=_ADDRESS, vat_id="198765432102003")
    assert party.vat_id == "198765432102003"


def test_invalid_trn_rejected() -> None:
    with pytest.raises(ValidationError, match="15 digits"):
        AEParty(name="Party Trade Name", address=_ADDRESS, vat_id="12345")


def test_peppol_participant_id_derived_from_trn() -> None:
    party = AEParty(name="Buyer Trade Name", address=_ADDRESS, vat_id="134567890123003")
    assert party.electronic_address == "1345678901"
    assert party.electronic_address_scheme == "0235"


def test_explicit_electronic_address_not_overridden() -> None:
    party = AEParty(
        name="Party Trade Name",
        address=_ADDRESS,
        vat_id="198765432102003",
        electronic_address="9999999999",
        electronic_address_scheme="0088",
    )
    assert party.electronic_address == "9999999999"
    assert party.electronic_address_scheme == "0088"


def test_trade_license_number_distinct_from_trn() -> None:
    party = AEParty(
        name="Party Trade Name",
        address=_ADDRESS,
        vat_id="198765432102003",
        trade_license_number="112345678900003",
    )
    assert party.trade_license_number == "112345678900003"
    assert party.trade_license_number != party.vat_id


def test_tin_only_party_accepted() -> None:
    party = AEParty(name="Sole Trader", address=_ADDRESS, tin="1234567890")
    assert party.vat_id is None
    assert party.electronic_address == "1234567890"
    assert party.electronic_address_scheme == "0235"


def test_party_without_trn_or_tin_accepted() -> None:
    """A buyer may lack both; the seller requirement is enforced on the invoice."""
    party = AEParty(name="Nobody", address=_ADDRESS)
    assert party.electronic_address is None


def test_seller_without_trn_or_tin_rejected() -> None:
    data = invoice_data()
    data["seller"]["vat_id"] = None
    with pytest.raises(ValidationError, match="TRN"):
        AEInvoice.model_validate(data)


@pytest.mark.parametrize("tin", ["123456789", "12345678901", "12345A7890"])
def test_invalid_tin_rejected(tin: str) -> None:
    with pytest.raises(ValidationError):
        AEParty(name="Sole Trader", address=_ADDRESS, tin=tin)


def test_explicit_tin_preferred_for_participant_id() -> None:
    party = AEParty(name="Party", address=_ADDRESS, vat_id="198765432102003", tin="5555555555")
    assert party.electronic_address == "5555555555"
