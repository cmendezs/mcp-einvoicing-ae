"""UBL 2.1 serializer and parser for PINT AE 1.0.5 (billing and self-billing).

Builds on core's ``EN16931ExtendedUBLSerializer`` and ``EN16931ExtendedUBLParser``
and adds the elements PINT AE needs that core does not model: ProfileExecutionID
(BTAE-02), credit note reason code (BTAE-03), principal and beneficiary parties,
deliver to address, AED total (BTAE-20), legal registration type and authority,
item gross price, commodity type and reverse charge goods codes, VAT exemption
reason codes on lines and allowances, and line amounts in AED (BTAE-08/10).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from lxml import etree
from mcp_einvoicing_core.en16931 import (
    EN16931AllowanceCharge,
    EN16931Invoice,
    EN16931LineItem,
    EN16931Party,
    EN16931PintInvoice,
)
from mcp_einvoicing_core.wire_formats import (
    UBL_NSMAP,
    EN16931ExtendedUBLParser,
    EN16931ExtendedUBLSerializer,
)
from mcp_einvoicing_core.xml_utils import safe_fromstring

from mcp_einvoicing_ae.models.invoice import (
    CREDIT_NOTE_TYPE_CODES,
    AEInvoice,
    AEInvoiceLine,
    AEVatCategory,
)
from mcp_einvoicing_ae.models.party import AEParty
from mcp_einvoicing_ae.standards.pint_ae import CUSTOMIZATION_IDS

_CAC = UBL_NSMAP["cac"]
_CBC = UBL_NSMAP["cbc"]
_NS = {"cac": _CAC, "cbc": _CBC}

_AED_TOTAL_TYPE = "aedtotal-incl-vat"

# UBL 2.1 root sequence, limited to the elements this serializer can write.
_ORDER = (
    "UBLExtensions", "CustomizationID", "ProfileID", "ProfileExecutionID", "ID",
    "CopyIndicator", "UUID", "IssueDate", "IssueTime", "DueDate", "TaxPointDate",
    "InvoiceTypeCode", "CreditNoteTypeCode", "Note", "DocumentCurrencyCode",
    "TaxCurrencyCode", "BuyerReference", "InvoicePeriod", "DiscrepancyResponse",
    "OrderReference", "BillingReference", "ContractDocumentReference",
    "AdditionalDocumentReference", "ProjectReference", "AccountingSupplierParty",
    "AccountingCustomerParty", "BuyerCustomerParty", "SellerSupplierParty",
    "TaxRepresentativeParty", "Delivery", "PaymentMeans", "PaymentTerms",
    "AllowanceCharge", "TaxExchangeRate", "TaxTotal", "LegalMonetaryTotal",
    "InvoiceLine", "CreditNoteLine",
)  # fmt: skip
_ITEM_ORDER = (
    "Description", "Name", "BuyersItemIdentification", "SellersItemIdentification",
    "StandardItemIdentification", "AdditionalItemIdentification",
    "CommodityClassification", "ClassifiedTaxCategory",
)  # fmt: skip


def _q(local: str, ns: str = _CAC) -> str:
    return f"{{{ns}}}{local}"


def _el(local: str, ns: str = _CAC, text: str | None = None) -> etree._Element:
    element = etree.Element(_q(local, ns))
    if text is not None:
        element.text = text
    return element


def _child(parent: etree._Element, local: str, ns: str = _CAC, text: str | None = None) -> Any:
    element = _el(local, ns, text)
    parent.append(element)
    return element


def _insert(parent: etree._Element, element: etree._Element, order: tuple[str, ...]) -> None:
    rank = order.index(etree.QName(element).localname)
    for position, child in enumerate(parent):
        name = etree.QName(child).localname
        if name in order and order.index(name) > rank:
            parent.insert(position, element)
            return
    parent.append(element)


def _plain(value: Decimal) -> str:
    return format(value.normalize(), "f") if value else "0"


def _money(value: Decimal) -> str:
    return _plain(value.quantize(Decimal("0.01")))


class AEUBLSerializer(EN16931ExtendedUBLSerializer):
    """Serialize an ``AEInvoice`` to UBL 2.1 XML bytes."""

    _emit_item_price_extension = True
    _categories_without_rate = frozenset({"O", "E"})
    _credit_note_type_codes = CREDIT_NOTE_TYPE_CODES

    _invoice: AEInvoice
    _line: AEInvoiceLine

    def serialize(self, invoice: EN16931Invoice) -> bytes:
        root = self._build_root(invoice)
        # PINT AE forbids empty elements (ibr-079), e.g. an omitted postcode.
        for element in list(root.iter())[::-1]:
            parent = element.getparent()
            if parent is not None and len(element) == 0 and not (element.text or "").strip():
                parent.remove(element)
        return self._to_bytes(root)

    def _build_root(self, invoice: EN16931Invoice) -> etree._Element:
        if not isinstance(invoice, AEInvoice):
            raise TypeError("AEUBLSerializer needs an AEInvoice.")
        self._invoice = invoice
        root = super()._build_root(invoice)

        def add(element: etree._Element) -> None:
            _insert(root, element, _ORDER)

        add(_el("ProfileExecutionID", _CBC, invoice.profile_execution_id))
        if invoice.credit_note_reason_code:
            response = _el("DiscrepancyResponse")
            _child(response, "ResponseCode", _CBC, invoice.credit_note_reason_code)
            add(response)
        if invoice.aed_total_incl_vat is not None:
            reference = _el("AdditionalDocumentReference")
            _child(reference, "ID", _CBC, "AED")
            _child(reference, "DocumentTypeCode", _CBC, _AED_TOTAL_TYPE)
            _child(reference, "DocumentDescription", _CBC, _money(invoice.aed_total_incl_vat))
            add(reference)
        for wrapper, value in (
            ("BuyerCustomerParty", invoice.beneficiary_id),
            ("SellerSupplierParty", invoice.principal_id),
        ):
            if value:
                element = _el(wrapper)
                party = _child(element, "Party")
                _child(_child(party, "PartyIdentification"), "ID", _CBC, value)
                add(element)
        self._add_delivery(root, invoice, add)
        self._add_allowance_reason_codes(root, invoice)
        return root

    def _add_delivery(self, root: etree._Element, invoice: AEInvoice, add: Any) -> None:
        address = invoice.delivery_address
        if not (address or invoice.delivery_party_name or invoice.delivery_terms):
            return
        delivery = root.find(_q("Delivery"))
        if delivery is None:
            delivery = _el("Delivery")
            add(delivery)
        if address is not None:
            location = _child(delivery, "DeliveryLocation")
            self._build_address(location, address)
            location[-1].tag = _q("Address")
        if invoice.delivery_party_name:
            party = _child(delivery, "DeliveryParty")
            name = _child(party, "PartyName")
            _child(name, "Name", _CBC, invoice.delivery_party_name)
        if invoice.delivery_terms:
            terms = _child(delivery, "DeliveryTerms")
            _child(terms, "ID", _CBC, invoice.delivery_terms)

    def _add_allowance_reason_codes(self, root: etree._Element, invoice: AEInvoice) -> None:
        elements = root.findall(_q("AllowanceCharge"))
        for element, allowance in zip(elements, invoice.allowances_charges, strict=True):
            self._add_category_reason_code(element, allowance)

    @staticmethod
    def _add_category_reason_code(
        element: etree._Element, allowance: EN16931AllowanceCharge
    ) -> None:
        code = getattr(allowance, "exemption_reason_code", None)
        if not code:
            return
        category = element.find(_q("TaxCategory"))
        assert category is not None  # noqa: S101 - core always writes it
        scheme = category.find(_q("TaxScheme"))
        assert scheme is not None  # noqa: S101
        scheme.addprevious(_el("TaxExemptionReasonCode", _CBC, code))

    def _build_party(self, parent: etree._Element, wrapper: str, party: EN16931Party) -> None:
        super()._build_party(parent, wrapper, party)
        if not isinstance(party, AEParty) or not party.legal_registration_authority:
            return
        company_id = parent[-1].find("cac:Party/cac:PartyLegalEntity/cbc:CompanyID", _NS)
        assert company_id is not None  # noqa: S101 - authority requires an identifier
        company_id.set("schemeAgencyName", party.legal_registration_authority)

    def _get_party_legal_entity_company_id(
        self, party: EN16931Party
    ) -> tuple[str, str | None] | None:
        """Legal registration with its type as ``schemeAgencyID`` (BTAE-15/16)."""
        if isinstance(party, AEParty) and party.legal_registration_id:
            return (party.legal_registration_id, party.legal_registration_type)
        return None

    def _get_party_tax_schemes(self, party: EN16931Party) -> list[tuple[str, str]]:
        """VAT number (IBT-031) then TIN (IBT-032, ``TaxScheme/ID`` ``TIN``)."""
        schemes = super()._get_party_tax_schemes(party)
        if isinstance(party, AEParty) and party.tin:
            schemes.append((party.tin, "TIN"))
        return schemes

    def _build_line(
        self,
        parent: etree._Element,
        line: EN16931LineItem,
        currency: str,
        line_tag: str,
        is_credit_note: bool,
    ) -> None:
        assert isinstance(line, AEInvoiceLine)  # noqa: S101 - guaranteed by AEInvoice
        self._line = line
        super()._build_line(parent, line, currency, line_tag, is_credit_note)
        element = parent[-1]
        # A line allowance or charge has no VAT category of its own in PINT AE.
        for allowance_el in element.findall(_q("AllowanceCharge")):
            category_el = allowance_el.find(_q("TaxCategory"))
            if category_el is not None:
                allowance_el.remove(category_el)

        item = element.find(_q("Item"))
        assert item is not None  # noqa: S101
        if line.service_accounting_code:
            identification = _el("AdditionalItemIdentification")
            value = _child(identification, "ID", _CBC, line.service_accounting_code)
            value.set("schemeID", "SAC")
            _insert(item, identification, _ITEM_ORDER)

        category = item.find(_q("ClassifiedTaxCategory"))
        assert category is not None  # noqa: S101
        scheme = category.find(_q("TaxScheme"))
        assert scheme is not None  # noqa: S101
        if line.exemption_reason_code:
            scheme.addprevious(_el("TaxExemptionReasonCode", _CBC, line.exemption_reason_code))
        if line.exemption_reason:
            scheme.addprevious(_el("TaxExemptionReason", _CBC, line.exemption_reason))

        self._add_price_details(element, line, currency)

    def _complete_lines(self, root: etree._Element, invoice: Any) -> None:  # type: ignore[override]
        """Add the commodity type and reverse charge codes beside BT-158."""
        super()._complete_lines(root, invoice)
        tag = "CreditNoteLine" if root.find(_q("CreditNoteLine")) is not None else "InvoiceLine"
        for element, line in zip(root.findall(_q(tag)), invoice.line_items, strict=True):
            if not (line.item_type or line.goods_type_code):
                continue
            item = element.find(_q("Item"))
            assert item is not None  # noqa: S101
            wrapper = item.find(_q("CommodityClassification"))
            if wrapper is None:
                wrapper = _el("CommodityClassification")
                _insert(item, wrapper, _ITEM_ORDER)
            position = 0
            if line.goods_type_code:
                wrapper.insert(position, _el("NatureCode", _CBC, line.goods_type_code))
                position += 1
            if line.item_type:
                wrapper.insert(position, _el("CommodityCode", _CBC, line.item_type))

    def _add_price_details(
        self, element: etree._Element, line: AEInvoiceLine, currency: str
    ) -> None:
        """Base quantity and gross price (IBT-148/149), required by ibr-126-ae."""
        price = element.find(_q("Price"))
        assert price is not None  # noqa: S101
        if price.find(_q("BaseQuantity", _CBC)) is None:
            quantity = _child(price, "BaseQuantity", _CBC, _plain(line.unit_price_base_quantity))
            quantity.set("unitCode", line.unit_code)
        gross = line.gross_unit_price if line.gross_unit_price is not None else line.unit_price
        discount = _child(price, "AllowanceCharge")
        _child(discount, "ChargeIndicator", _CBC, "false")
        for tag, amount in (("Amount", gross - line.unit_price), ("BaseAmount", gross)):
            _child(discount, tag, _CBC, _plain(amount)).set("currencyID", currency)

    def _build_item_price_extension(
        self, el: etree._Element, line: EN16931LineItem, currency: str
    ) -> None:
        """Line amount payable (BTAE-10) and line VAT (BTAE-08), always in AED.

        No VAT amount for category E (ibr-163-ae); zero for AE, O, Z and N.
        """
        invoice = self._invoice
        rate = invoice.exchange_rate if currency != "AED" and invoice.exchange_rate else Decimal(1)
        category = self._line.tax_category
        vat = Decimal("0")
        if category == AEVatCategory.STANDARD:
            vat = line.line_net_amount * line.tax_rate / Decimal("100")
        extension = _child(el, "ItemPriceExtension")
        amount = _child(extension, "Amount", _CBC, _money((line.line_net_amount + vat) * rate))
        amount.set("currencyID", "AED")
        if category != AEVatCategory.EXEMPT:
            total = _child(extension, "TaxTotal")
            _child(total, "TaxAmount", _CBC, _money(vat * rate)).set("currencyID", "AED")


class AEUBLParser(EN16931ExtendedUBLParser):
    """Parse PINT AE UBL 2.1 into an ``AEInvoice``, with the AE fields."""

    _invoice_model = EN16931PintInvoice

    def parse(self, xml_bytes: bytes) -> AEInvoice:
        root = safe_fromstring(xml_bytes)
        base = super()._extract(root)
        data = base.model_dump()

        def text(element: etree._Element, path: str) -> str | None:
            found = element.find(path, _NS)
            value = found.text.strip() if found is not None and found.text else ""
            return value or None

        customization = data["profile"]
        data["variant"] = next(
            (name for name, urn in CUSTOMIZATION_IDS.items() if urn == customization), None
        )
        data["profile_execution_id"] = text(root, "cbc:ProfileExecutionID")
        data["credit_note_reason_code"] = text(root, "cac:DiscrepancyResponse/cbc:ResponseCode")
        data["principal_id"] = text(
            root, "cac:SellerSupplierParty/cac:Party/cac:PartyIdentification/cbc:ID"
        )
        data["beneficiary_id"] = text(
            root, "cac:BuyerCustomerParty/cac:Party/cac:PartyIdentification/cbc:ID"
        )
        data["delivery_party_name"] = text(
            root, "cac:Delivery/cac:DeliveryParty/cac:PartyName/cbc:Name"
        )
        data["delivery_terms"] = text(root, "cac:Delivery/cac:DeliveryTerms/cbc:ID")
        address = root.find("cac:Delivery/cac:DeliveryLocation/cac:Address", _NS)
        if address is not None:
            parsed: dict[str, Any] = self._parse_address(address).model_dump()
            parsed["line_three"] = text(address, "cac:AddressLine/cbc:Line")
            parsed["country_subentity_code"] = text(address, "cbc:CountrySubentityCode")
            data["delivery_address"] = parsed

        aed = [a for a in data["attachments"] if a["document_type_code"] == _AED_TOTAL_TYPE]
        if aed:
            data["aed_total_incl_vat"] = aed[0]["description"]
            data["attachments"] = [a for a in data["attachments"] if a not in aed]

        for field, wrapper in (
            ("seller", "AccountingSupplierParty"),
            ("buyer", "AccountingCustomerParty"),
        ):
            party = root.find(f"cac:{wrapper}/cac:Party", _NS)
            if party is None:
                continue
            company = party.find("cac:PartyLegalEntity/cbc:CompanyID", _NS)
            if company is not None:
                data[field]["legal_registration_type"] = company.get("schemeAgencyID")
                data[field]["legal_registration_authority"] = company.get("schemeAgencyName")
            for scheme in party.findall("cac:PartyTaxScheme", _NS):
                if text(scheme, "cac:TaxScheme/cbc:ID") == "TIN":
                    data[field]["tin"] = text(scheme, "cbc:CompanyID")

        self._add_allowance_codes(
            data["allowances_charges"], root.findall("cac:AllowanceCharge", _NS)
        )
        tag = (
            "cac:CreditNoteLine"
            if root.find("cac:CreditNoteLine", _NS) is not None
            else "cac:InvoiceLine"
        )
        for line, element in zip(data["line_items"], root.findall(tag, _NS), strict=True):
            self._add_line_fields(line, element, text)

        return AEInvoice.model_validate(data)

    @staticmethod
    def _add_allowance_codes(
        allowances: list[dict[str, Any]], elements: list[etree._Element]
    ) -> None:
        for allowance, element in zip(allowances, elements, strict=True):
            code = element.findtext("cac:TaxCategory/cbc:TaxExemptionReasonCode", namespaces=_NS)
            if code:
                allowance["exemption_reason_code"] = code.strip()

    def _add_line_fields(self, line: dict[str, Any], element: etree._Element, text: Any) -> None:
        for allowance, allowance_el in zip(
            line["line_allowances"], element.findall("cac:AllowanceCharge", _NS), strict=True
        ):
            if allowance_el.find("cac:TaxCategory", _NS) is None:
                allowance["tax_category"], allowance["tax_rate"] = "", Decimal("0")
        base = "cac:Item/cac:ClassifiedTaxCategory/cbc:"
        line["exemption_reason_code"] = text(element, base + "TaxExemptionReasonCode")
        line["exemption_reason"] = text(element, base + "TaxExemptionReason")
        commodity = "cac:Item/cac:CommodityClassification/cbc:"
        line["item_type"] = text(element, commodity + "CommodityCode")
        line["goods_type_code"] = text(element, commodity + "NatureCode")
        # A classification wrapper that holds only type codes has no BT-158 entry.
        line["classifications"] = [c for c in line["classifications"] if c["code"]]
        line["service_accounting_code"] = text(
            element, "cac:Item/cac:AdditionalItemIdentification/cbc:ID[@schemeID='SAC']"
        )
        gross = text(element, "cac:Price/cac:AllowanceCharge/cbc:BaseAmount")
        line["gross_unit_price"] = gross
