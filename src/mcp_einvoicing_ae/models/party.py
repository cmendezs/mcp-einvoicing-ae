"""UAE trading party, extending mcp-einvoicing-core's ``EN16931ExtendedParty``.

Field sources: the PINT AE 1.0.5 specification (syntax binding and ``ibr-*-ae``
rules) and the UAE Electronic Invoicing Guidelines V2.1.

- TRN (IBT-031 / IBT-048): 15 digits, carried in ``vat_id``. Format-checked with
  ``TaxIdentifier.validate_ae_trn()`` when the party address is in ``AE``; a foreign
  buyer keeps its own VAT number.
- TIN: 10 digits. A VAT-registered party's TIN is the first 10 digits of its TRN and
  is used as the Peppol participant identifier (scheme ``0235``). A seller that is not
  VAT-registered supplies ``tin``, written as a ``PartyTaxScheme`` with
  ``TaxScheme/ID`` ``TIN`` (IBT-032).
- Legal registration (IBT-030 / IBT-047): ``legal_registration_id`` with
  ``legal_registration_type`` (``schemeAgencyID``: ``TL``, ``EID``, ``PAS`` or ``CD``,
  BTAE-15/16) and ``legal_registration_authority`` (``schemeAgencyName``: the issuing
  authority for ``TL``, BTAE-11/12, or the passport issuing country for ``PAS``).
  ``trade_license_number`` is a shortcut for a ``TL`` registration.
"""

from __future__ import annotations

from typing import Any, Literal

from mcp_einvoicing_core.en16931 import EN16931ExtendedAddress, EN16931ExtendedParty
from mcp_einvoicing_core.models import TaxIdentifier
from pydantic import BaseModel, Field, field_validator, model_validator

from mcp_einvoicing_ae.standards.pint_ae import PEPPOL_PARTICIPANT_SCHEME

AELegalRegistrationType = Literal["TL", "EID", "PAS", "CD"]


class AEAddress(EN16931ExtendedAddress):
    """Postal address. PINT AE has no mandatory postcode, and a foreign buyer may omit
    street or city: an empty value is not written. UAE parties need street, city and
    the emirate code in ``region`` (rules ibr-143-ae, ibr-144-ae, ibr-128-ae).
    """

    line_one: str = Field("", description="Street (BT-35 / BT-50)")
    city: str = Field("", description="City (BT-37 / BT-52)")
    postcode: str = Field("", description="Postcode (BT-38 / BT-53)")


def as_address_data(value: Any) -> Any:
    """Accept any core address model where an ``AEAddress`` is expected."""
    if isinstance(value, BaseModel) and not isinstance(value, AEAddress):
        return value.model_dump()
    return value


class AEParty(EN16931ExtendedParty):
    """UAE trading party (seller BG-4 or buyer BG-7).

    The seller needs ``vat_id`` or ``tin`` (rule ibr-177-ae, checked on the invoice).
    """

    address: AEAddress

    vat_id: str | None = Field(
        default=None,
        description="VAT number (IBT-031 / IBT-048): the 15-digit TRN for a UAE party.",
    )
    tin: str | None = Field(
        default=None,
        pattern=r"^\d{10}$",
        description="10-digit Tax Identification Number (IBT-032, TaxScheme/ID 'TIN').",
    )
    trade_license_number: str | None = Field(
        default=None,
        min_length=1,
        description=(
            "Trade License number. Shortcut for legal_registration_id with "
            "legal_registration_type 'TL' (IBT-030 / IBT-047)."
        ),
    )
    legal_registration_type: AELegalRegistrationType | None = Field(
        default=None, description="Legal registration identifier type (BTAE-15 / BTAE-16)"
    )
    legal_registration_authority: str | None = Field(
        default=None,
        min_length=1,
        description=(
            "Issuing authority name (BTAE-11 / BTAE-12) for 'TL', or the ISO 3166-1 alpha-2 "
            "passport issuing country for 'PAS'."
        ),
    )

    @field_validator("address", mode="before")
    @classmethod
    def _accept_core_address(cls, value: Any) -> Any:
        return as_address_data(value)

    @model_validator(mode="after")
    def _check_trn_format(self) -> AEParty:
        if self.vat_id is not None and self.address.country_code == "AE":
            ok, error = TaxIdentifier.validate_ae_trn(self.vat_id)
            if not ok:
                raise ValueError(f"Invalid TRN in vat_id: {error}")
        return self

    @model_validator(mode="after")
    def _resolve_legal_registration(self) -> AEParty:
        licence = self.trade_license_number
        if licence is not None:
            if self.legal_registration_id not in (None, licence):
                raise ValueError(
                    "trade_license_number and legal_registration_id differ: give one of them."
                )
            if self.legal_registration_type not in (None, "TL"):
                raise ValueError("trade_license_number needs legal_registration_type 'TL' or none.")
            self.legal_registration_id = licence
            self.legal_registration_type = "TL"
        elif self.legal_registration_type == "TL":
            self.trade_license_number = self.legal_registration_id
        if self.legal_registration_id is None and (
            self.legal_registration_type or self.legal_registration_authority
        ):
            raise ValueError(
                "legal_registration_type and legal_registration_authority need "
                "legal_registration_id."
            )
        return self

    @model_validator(mode="after")
    def _derive_peppol_participant_id(self) -> AEParty:
        """Default the Peppol participant identifier of a UAE party to its TIN.

        Uses ``tin`` when supplied, else the first 10 digits of the TRN (UAE
        Electronic Invoicing Guidelines V2.1, section 2 and Appendix 6).
        """
        if self.electronic_address is None and self.address.country_code == "AE":
            self.electronic_address = self.tin or (self.vat_id[:10] if self.vat_id else None)
            if self.electronic_address and self.electronic_address_scheme is None:
                self.electronic_address_scheme = PEPPOL_PARTICIPANT_SCHEME
        return self
