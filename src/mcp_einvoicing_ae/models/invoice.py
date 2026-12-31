"""UAE invoice models: PINT AE 1.0.5 billing and self-billing.

PINT AE is a UBL 2.1 specialisation of the Peppol PINT model, so ``AEInvoice``
extends core's ``EN16931PintInvoice`` (itself an ``EN16931Invoice``). ``profile``
holds the BT-24 URN and ``business_process`` the BT-23 URN; ``variant`` resolves
both, and the default ``invoice_type_code``, for callers who do not want to look
up URNs.

The PINT AE business rules are not implemented here: they run from the operator's
rules folder (see ``validators/schematron.py``). The model only refuses input it
cannot write, or that no rule set would accept.
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Any, ClassVar, Literal

from mcp_einvoicing_core.en16931 import (
    EN16931AllowanceCharge,
    EN16931ExtendedLineItem,
    EN16931PintInvoice,
)
from pydantic import Field, field_validator, model_validator

from mcp_einvoicing_ae.models.party import AEAddress, AEParty, as_address_data
from mcp_einvoicing_ae.standards.pint_ae import (
    CUSTOMIZATION_IDS,
    DEFAULT_INVOICE_TYPE_CODE,
    PROFILE_IDS,
)

AEProfileVariant = Literal["billing", "selfbilling"]

#: Type codes written under a UBL ``CreditNote`` root.
CREDIT_NOTE_TYPE_CODES = frozenset({"381", "81", "261"})


class AEVatCategory(StrEnum):
    """VAT category codes PINT AE accepts (rule ibr-139-ae)."""

    STANDARD = "S"
    REVERSE_CHARGE = "AE"
    EXEMPT = "E"
    NOT_SUBJECT = "O"
    ZERO_RATED = "Z"
    MARGIN_SCHEME = "N"


# Standard UAE VAT rate (rule ibr-190-ae).
AE_STANDARD_VAT_RATE = Decimal("5.00")


class AEAllowanceCharge(EN16931AllowanceCharge):
    """Allowance or charge with the VAT exemption reason code PINT AE asks for on E."""

    exemption_reason_code: str | None = Field(
        None,
        description="Exemption reason code of the VAT category (IBT-196 / IBT-198)",
    )


class AELineAllowanceCharge(EN16931AllowanceCharge):
    """Line allowance or charge (IBG-27 / IBG-28).

    PINT AE gives it no VAT category of its own: it follows the line. ``tax_category``
    and ``tax_rate`` may be left out, and are refused when they differ from the line.
    """

    tax_category: str = ""
    tax_rate: Decimal = Decimal("0")


class AEInvoiceLine(EN16931ExtendedLineItem):
    """PINT AE invoice line (IBG-25)."""

    tax_category: AEVatCategory = AEVatCategory.STANDARD
    line_allowances: list[AELineAllowanceCharge] = Field(default_factory=list)  # type: ignore[assignment]
    gross_unit_price: Decimal | None = Field(
        None,
        ge=Decimal("0"),
        description="Item gross price (IBT-148). Defaults to unit_price (no discount).",
    )
    exemption_reason_code: str | None = Field(
        None, description="VAT exemption reason code, required for category E (ibr-167-ae)"
    )
    exemption_reason: str | None = Field(None, description="VAT exemption reason text")
    item_type: Literal["G", "S", "B"] | None = Field(
        None, description="Item type (BTAE-13): G goods, S services, B both"
    )
    goods_type_code: str | None = Field(
        None,
        description="Type of goods or services subject to reverse charge, cbc:NatureCode",
    )
    service_accounting_code: str | None = Field(
        None, description="Service accounting code (BTAE-17), written with schemeID SAC"
    )

    @model_validator(mode="after")
    def _check_tax_rate_matches_category(self) -> AEInvoiceLine:
        """S carries 5.00% (ibr-190-ae); E, O and Z carry 0; N is above 0.

        Reverse charge (AE) lines carry the rate that applies, with no VAT charged
        (official reverse charge example).
        """
        category = self.tax_category
        if category == AEVatCategory.STANDARD and self.tax_rate != AE_STANDARD_VAT_RATE:
            raise ValueError(
                f"Standard-rated line (category S) must carry tax_rate="
                f"{AE_STANDARD_VAT_RATE}, got {self.tax_rate} (ibr-190-ae)"
            )
        if category in (
            AEVatCategory.EXEMPT,
            AEVatCategory.NOT_SUBJECT,
            AEVatCategory.ZERO_RATED,
        ) and self.tax_rate != Decimal("0"):
            raise ValueError(
                f"Category {category.value!r} lines must carry tax_rate=0, got {self.tax_rate}"
            )
        if category == AEVatCategory.MARGIN_SCHEME and self.tax_rate <= 0:
            raise ValueError("Category 'N' lines must carry a tax_rate above 0 (ibr-111-ae)")
        for allowance in self.line_allowances:
            if allowance.tax_category not in ("", category.value) or allowance.tax_rate not in (
                Decimal("0"),
                self.tax_rate,
            ):
                raise ValueError(
                    "A line allowance or charge takes the VAT category and rate of its line."
                )
        if self.gross_unit_price is not None and self.gross_unit_price < self.unit_price:
            raise ValueError("gross_unit_price (IBT-148) cannot be below unit_price (IBT-146)")
        return self


class AEInvoice(EN16931PintInvoice):
    """UAE e-invoice, PINT AE billing or self-billing profile.

    ``tax_point_date_code`` is the Frequency of billing (IBT-008) in PINT AE.
    Pass either ``variant`` or explicit ``profile`` and ``business_process``.
    """

    _allowed_profiles: ClassVar[frozenset[str]] = frozenset(CUSTOMIZATION_IDS.values())

    variant: AEProfileVariant | None = None
    profile_execution_id: str = Field(
        ...,
        pattern=r"^[01]{8}$",
        description=(
            "Invoice transaction type code (BTAE-02), 8 flags: free trade zone, deemed supply, "
            "margin scheme, summary invoice, continuous supply, disclosed agent, e-commerce, "
            "exports. Written as cbc:ProfileExecutionID."
        ),
    )
    seller: AEParty
    buyer: AEParty
    line_items: list[AEInvoiceLine]  # type: ignore[assignment]
    allowances_charges: list[AEAllowanceCharge] = Field(default_factory=list)  # type: ignore[assignment]
    currency_code: str = "AED"

    credit_note_reason_code: str | None = Field(
        None, description="Credit note reason code (BTAE-03), cac:DiscrepancyResponse"
    )
    principal_id: str | None = Field(
        None,
        description="Principal ID (BTAE-14) of disclosed agent billing, cac:SellerSupplierParty",
    )
    beneficiary_id: str | None = Field(
        None, description="Beneficiary ID of a free trade zone supply, cac:BuyerCustomerParty"
    )
    delivery_address: AEAddress | None = Field(
        None, description="Deliver to address (IBG-15), for e-commerce and export invoices"
    )
    delivery_party_name: str | None = Field(None, description="Deliver to party name")
    delivery_terms: str | None = Field(None, description="Delivery terms code (Incoterms)")
    aed_total_incl_vat: Decimal | None = Field(
        None,
        description=(
            "Invoice total with VAT in AED (BTAE-20), required when the invoice currency is not AED"
        ),
    )

    @field_validator("delivery_address", mode="before")
    @classmethod
    def _accept_core_address(cls, value: Any) -> Any:
        return as_address_data(value)

    @model_validator(mode="before")
    @classmethod
    def _resolve_variant(cls, data: Any) -> Any:
        """Fill ``profile``/``business_process``/``invoice_type_code`` from ``variant``."""
        if not isinstance(data, dict):
            return data
        variant: AEProfileVariant = data.get("variant") or "billing"
        data = dict(data)
        data.setdefault("profile", CUSTOMIZATION_IDS[variant])
        data.setdefault("business_process", PROFILE_IDS[variant])
        data.setdefault("invoice_type_code", DEFAULT_INVOICE_TYPE_CODE[variant])
        data.setdefault("variant", variant)
        return data

    @model_validator(mode="after")
    def _require_document_uuid(self) -> AEInvoice:
        """ibr-193-ae: cbc:UUID (BTAE-07) is mandatory."""
        if not self.document_uuid:
            raise ValueError(
                "document_uuid is mandatory for PINT AE invoices (BTAE-07, ibr-193-ae)"
            )
        return self

    @model_validator(mode="after")
    def _require_seller_tax_identifier(self) -> AEInvoice:
        """ibr-177-ae: the seller needs a TRN or a TIN."""
        if self.seller.vat_id is None and self.seller.tin is None:
            raise ValueError("seller needs vat_id (TRN) or tin (ibr-177-ae)")
        return self

    @model_validator(mode="after")
    def _refuse_unwritable_fields(self) -> AEInvoice:
        """Refuse fields PINT AE has no place for, rather than drop or misplace them."""
        if self.invoice_type_code_name:
            raise ValueError("invoice_type_code_name has no place in PINT AE.")
        if self.credit_note_reason_code and self.invoice_type_code not in CREDIT_NOTE_TYPE_CODES:
            raise ValueError("credit_note_reason_code applies to credit notes only.")
        if self.tax_representative is not None:
            written = {"name", "address", "vat_id"}
            extra = [
                name
                for name, value in self.tax_representative
                if name not in written and value not in (None, [])
            ]
            if extra:
                raise ValueError(
                    f"tax_representative carries name, address and vat_id only, not {extra}."
                )
        return self

    @model_validator(mode="after")
    def _require_exchange_rate(self) -> AEInvoice:
        """A foreign currency invoice states its line amounts in AED (BTAE-08/10)."""
        if self.currency_code != "AED" and self.exchange_rate is None:
            raise ValueError(
                "exchange_rate is required when currency_code is not AED: the line amounts "
                "in AED (BTAE-08, BTAE-10) are computed from it."
            )
        return self
