"""UAE trading party — extends mcp-einvoicing-core's EN16931Party.

Field sources (the package's own compliance reference, "Party-identifier
formats", retrieved 2026-08-26 from specs/pint-ae/trn-invoice/example/Standard
tax invoice.xml):

- TRN (Tax Registration Number): 15-digit numeric, carried in `vat_id`
  (cac:PartyTaxScheme/cbc:CompanyID, IBT-031/IBT-048). Format-validated via
  mcp_einvoicing_core.models.TaxIdentifier.validate_ae_trn() — no check-digit
  algorithm has been confirmed in any supplied source, so only format is checked.
- TIN (Tax Identification Number / Peppol Participant Identifier): 10 digits,
  scheme "0235" (cbc:EndpointID schemeID="0235"). A VAT-registered party's TIN
  is the first 10 digits of its TRN and is auto-derived from `vat_id` when
  `electronic_address` is not supplied. A party that is not VAT-registered
  supplies `tin` instead, carried as a second cac:PartyTaxScheme with
  TaxScheme/ID "TIN" (IBT-032, rule ibr-177-ae; guidelines V2.1 Appendix 6,
  example specs/pint-ae/trn-invoice/example/Seller-TIN-identifier.xml).
- Trade License number: a distinct identifier from the TRN
  (cac:PartyLegalEntity/cbc:CompanyID, schemeAgencyID="TL", IBT-030/IBT-047,
  BTAE-11/12/15/16). Do not conflate with the TRN.
"""

from __future__ import annotations

from mcp_einvoicing_core.en16931 import EN16931Party
from mcp_einvoicing_core.models import TaxIdentifier
from pydantic import Field, field_validator, model_validator

from mcp_einvoicing_ae.standards.pint_ae import PEPPOL_PARTICIPANT_SCHEME


class AEParty(EN16931Party):
    """UAE trading party (seller BG-4 or buyer BG-7).

    ``vat_id`` carries the 15-digit TRN and ``tin`` the 10-digit TIN; at least
    one of the two is required (ibr-177-ae). ``trade_license_number`` is a
    separate identifier (schemeAgencyID="TL") and must not be conflated
    with the TRN.
    """

    vat_id: str | None = Field(
        default=None,
        description="15-digit TRN (BT-31 / BT-48). Omit for a party that is not VAT-registered.",
    )
    tin: str | None = Field(
        default=None,
        pattern=r"^\d{10}$",
        description=(
            "10-digit Tax Identification Number (IBT-032, TaxScheme/ID 'TIN'). Required "
            "when the party has no VAT TRN; optional alongside one."
        ),
    )
    trade_license_number: str | None = Field(
        default=None,
        description=(
            "Trade License number issued by the Trade License issuing Authority "
            "(IBT-030 / IBT-047, BTAE-11/12/15/16) — distinct from the TRN."
        ),
    )

    @field_validator("vat_id")
    @classmethod
    def _validate_trn_format(cls, v: str | None) -> str | None:
        if v is None:
            return v
        ok, error = TaxIdentifier.validate_ae_trn(v)
        if not ok:
            raise ValueError(f"Invalid TRN in vat_id: {error}")
        return v

    @model_validator(mode="after")
    def _require_tax_identifier(self) -> AEParty:
        """ibr-177-ae: a seller tax registration (TRN or TIN) must be present."""
        if self.vat_id is None and self.tin is None:
            raise ValueError("Either vat_id (15-digit TRN) or tin (10-digit TIN) is required")
        return self

    @model_validator(mode="after")
    def _derive_peppol_participant_id(self) -> AEParty:
        """Default the Peppol participant identifier to the TIN.

        Uses ``tin`` when supplied, else the first 10 digits of the TRN. Source:
        specs/guidelines/UAE-Electronic-Invoicing-Guidelines_V-2.1-25November2026.pdf,
        section 2 (Highlights) and Appendix 6: the TIN is a 10-digit identifier, and
        for a VAT-registered Person it is the first 10 digits of the TRN.
        """
        if self.electronic_address is None:
            tin = self.tin or (self.vat_id[:10] if self.vat_id else None)
            self.electronic_address = tin
        if self.electronic_address_scheme is None:
            self.electronic_address_scheme = PEPPOL_PARTICIPANT_SCHEME
        return self
