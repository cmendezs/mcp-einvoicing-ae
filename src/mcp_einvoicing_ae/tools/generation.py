"""UAE invoice generation — subclasses BaseDocumentGenerator from mcp-einvoicing-core.

Uses AEUBLSerializer (see ``wire_formats``), built on core's
EN16931ExtendedUBLSerializer.
"""

from __future__ import annotations

from typing import Annotated, Any

from mcp_einvoicing_core import BaseDocumentGenerator, DocumentGenerationError
from mcp_einvoicing_core.input_check import find_unknown_fields
from pydantic import BaseModel

from mcp_einvoicing_ae.models.invoice import AEInvoice, AEProfileVariant
from mcp_einvoicing_ae.models.tdd import AETaxDataDocument
from mcp_einvoicing_ae.standards.pint_ae import CUSTOMIZATION_IDS, PROFILE_IDS
from mcp_einvoicing_ae.tdd_wire_format import AETDDSerializer
from mcp_einvoicing_ae.wire_formats import AEUBLSerializer


def _refuse_unknown(model: type[BaseModel], data: dict[str, Any]) -> None:
    unknown = find_unknown_fields(model, data)
    if unknown:
        raise DocumentGenerationError(
            "Unknown fields, nothing generated: " + ", ".join(str(field) for field in unknown)
        )


class AEDocumentGenerator(BaseDocumentGenerator[AEInvoice]):
    """UAE PINT AE UBL 2.1 document generator (billing + self-billing).

    Subclasses ``BaseDocumentGenerator`` and implements ``generate()``.
    Tools are exposed as instance methods so they can be registered on
    ``EInvoicingMCPServer``.
    """

    def get_format_name(self) -> str:
        return "UBL-2.1"

    def get_country_code(self) -> str:
        return "AE"

    def generate(self, document: AEInvoice) -> str:
        """Serialize an ``AEInvoice`` to a UBL 2.1 XML string."""
        return AEUBLSerializer().serialize(document).decode("utf-8")

    async def generate_invoice_ae(
        self,
        invoice_data: Annotated[dict[str, Any], "Invoice fields matching the AEInvoice schema"],
        variant: Annotated[
            AEProfileVariant,
            "PINT AE profile variant: 'billing' (default) or 'selfbilling'",
        ] = "billing",
    ) -> dict[str, object]:
        """Generate a PINT AE 1.0.5 UBL 2.1 invoice or credit note from structured data.

        Applies the CustomizationID (BT-24) and ProfileID (BT-23) of the variant.
        Type codes 381, 81 and 261 give a ``CreditNote``. A field the model does
        not know is refused, never dropped. Generation does not run the PINT AE
        rules: call ``validate_invoice_ae`` on the result.

        Returns a dict with ``xml``, ``customization_id`` and ``profile_id``.
        """
        try:
            data = {**invoice_data, "variant": variant}
            _refuse_unknown(AEInvoice, data)
            xml_string = self.generate(AEInvoice.model_validate(data))
        except DocumentGenerationError:
            raise
        except Exception as exc:
            raise DocumentGenerationError(str(exc)) from exc

        return {
            "xml": xml_string,
            "customization_id": CUSTOMIZATION_IDS[variant],
            "profile_id": PROFILE_IDS[variant],
        }

    async def generate_tdd_ae(
        self,
        tdd_data: Annotated[
            dict[str, Any], "Tax Data Document fields matching the AETaxDataDocument schema"
        ],
    ) -> dict[str, object]:
        """Generate a Peppol AE Tax Data Document (``pxs:TaxData``) XML from structured data.

        The TDD is the 5th-corner report sent to the tax authority (via the
        reporting service provider, C5) for each issued or received PINT AE
        invoice. It carries its own namespace (``urn:peppol:schema:taxdata:1.0``),
        a summary of the reported invoice, and the full source invoice embedded
        in ``pxs:SourceDocument``. This tool builds the document only: sending it
        is a Peppol access-point function (the TDD travels over the Peppol network
        in an SBDH whose Sender/Receiver match ``ReportingParty``/``ReceivingParty``).

        Rules enforced before emitting (TDD Schematron ibr-tdd-*): exactly one
        reported transaction, reported-document identifiers and amounts present,
        a source document present, a timezone on ``issue_time``, a mandatory
        reporters representative, and receiver scheme ``0242``.

        Returns a dict with:
        - ``xml``: the generated ``pxs:TaxData`` XML string
        - ``customization_id``: the CustomizationID applied
        - ``profile_id``: the ProfileID applied
        """
        try:
            _refuse_unknown(AETaxDataDocument, tdd_data)
            tdd = AETaxDataDocument.model_validate(tdd_data)
            xml_string = AETDDSerializer().serialize(tdd).decode("utf-8")
        except DocumentGenerationError:
            raise
        except Exception as exc:
            raise DocumentGenerationError(str(exc)) from exc
        return {
            "xml": xml_string,
            "customization_id": tdd.customization_id,
            "profile_id": tdd.profile_id,
        }
