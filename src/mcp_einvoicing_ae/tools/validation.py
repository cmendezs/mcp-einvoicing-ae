"""PINT AE invoice and Peppol AE TDD validation against operator-supplied rules.

The verdict comes from the official PINT AE 1.0.5 rules (the shared PINT rules
and the AE jurisdiction rules) and, for the TDD, from its XSD and Schematron.
See ``validators/schematron.py`` for the folders that hold them. A rule set
that cannot run makes the result ``valid: false`` with ``engine: "unavailable"``.

Running the XSLT files needs the ``xslt2`` extra (``saxonche``).
"""

from __future__ import annotations

from typing import Annotated, Any, cast

from lxml import etree
from mcp_einvoicing_core import BaseDocumentValidator, DocumentValidationResult
from mcp_einvoicing_core.rules_loader import RuleLoader, RuleSetRun, run_rule_set
from mcp_einvoicing_core.xml_utils import safe_fromstring

from mcp_einvoicing_ae.models.invoice import AEProfileVariant
from mcp_einvoicing_ae.standards.pint_ae import CUSTOMIZATION_IDS, TDD_NAMESPACE
from mcp_einvoicing_ae.validators import schematron

_CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
_INVOICE = "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice"
_CREDIT_NOTE = "{urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2}CreditNote"


def _result(
    runs: list[RuleSetRun], metadata: dict[str, Any], problems: list[str]
) -> DocumentValidationResult:
    errors = list(problems)
    warnings: list[str] = []
    for run in runs:
        if run.engine == "unavailable":
            errors.append(f"AE-VALIDATION-UNAVAILABLE: {run.name}: {run.reason}")
        errors += [f"{m.rule_id}: {m.text}" for m in run.errors]
        warnings += [f"{m.rule_id}: {m.text}" for m in run.warnings]
    ran = bool(runs) and all(run.engine == "run" for run in runs)
    return DocumentValidationResult(
        valid=ran and not problems and all(run.passed for run in runs),
        errors=errors,
        warnings=warnings,
        metadata={
            **metadata,
            "engine": "schematron-xslt" if ran else "unavailable",
            "rulesets": [run.model_dump(exclude={"errors", "warnings"}) for run in runs],
        },
    )


def _run(name: str, load: RuleLoader, document: bytes) -> RuleSetRun:
    return run_rule_set(name, load, document)


class AEDocumentValidator(BaseDocumentValidator):
    """UAE document validator: PINT AE invoices and Peppol AE TDD documents."""

    def get_schema_version(self) -> str:
        return f"PINT AE {schematron.PINT_AE_VERSION} / Peppol AE TDD {schematron.PINT_AE_VERSION}"

    def validate(self, document_content: str | bytes) -> DocumentValidationResult:
        xml = (
            document_content.encode("utf-8")
            if isinstance(document_content, str)
            else document_content
        )
        return self._validate_invoice(xml, None)

    def _validate_invoice(self, xml: bytes, variant: str | None) -> DocumentValidationResult:
        try:
            root = safe_fromstring(xml)
        except (etree.XMLSyntaxError, ValueError) as exc:
            return _result([], {"variant": variant}, [f"XML parse error: {exc}"])
        transaction = {_INVOICE: "trn-invoice", _CREDIT_NOTE: "trn-creditnote"}.get(str(root.tag))
        if transaction is None:
            return _result([], {"variant": variant}, ["Not a UBL Invoice or CreditNote."])

        if variant is None:
            customization = (root.findtext(f"{{{_CBC}}}CustomizationID") or "").strip()
            variant = next(
                (n for n, urn in CUSTOMIZATION_IDS.items() if urn == customization), None
            )
            if variant is None:
                return _result(
                    [], {"variant": None}, ["CustomizationID is not a PINT AE identifier."]
                )
        env = (
            schematron.SELFBILLING_DIR_ENV
            if variant == "selfbilling"
            else schematron.BILLING_DIR_ENV
        )
        runs = [
            _run(name, schematron.pint_loader(env, transaction, name), xml)
            for name in schematron.PINT_RULE_SETS
        ]
        return _result(runs, {"variant": variant, "transaction": transaction}, [])

    def _validate_tdd(self, xml: bytes) -> DocumentValidationResult:
        try:
            root = safe_fromstring(xml)
        except (etree.XMLSyntaxError, ValueError) as exc:
            return _result([], {}, [f"XML parse error: {exc}"])
        if root.tag != f"{{{TDD_NAMESPACE}}}TaxData":
            return _result([], {}, ["Not a Peppol AE Tax Data Document (pxs:TaxData)."])
        runs = [
            _run("tdd-xsd", schematron.tdd_xsd, xml),
            _run("peppol-ae-tdd", schematron.tdd_schematron, xml),
        ]
        return _result(runs, {}, [])

    async def validate_invoice_ae(
        self,
        xml: Annotated[str, "Raw PINT AE UBL 2.1 XML invoice or credit note"],
        variant: Annotated[
            AEProfileVariant | None,
            "PINT AE profile: 'billing' or 'selfbilling'. Read from CustomizationID when omitted.",
        ] = None,
    ) -> dict[str, object]:
        """Validate a PINT AE invoice against the official PINT AE 1.0.5 rules.

        Runs the shared PINT rules and the AE jurisdiction rules from the folder
        named by ``AE_PINT_BILLING_ARTEFACTS_DIR`` or
        ``AE_PINT_SELFBILLING_ARTEFACTS_DIR``. When a rule set cannot run, the
        result is ``valid: false`` with ``engine: "unavailable"``.
        """
        return cast(
            dict[str, object], self._validate_invoice(xml.encode("utf-8"), variant).to_dict()
        )

    async def validate_tdd_ae(
        self,
        xml: Annotated[str, "Raw Peppol AE Tax Data Document (TDD) XML content"],
    ) -> dict[str, object]:
        """Validate a Peppol AE Tax Data Document against its XSD and Schematron.

        Needs ``AE_TDD_ARTEFACTS_DIR`` and ``UBL_21_XSD_DIR``. When a rule set
        cannot run, the result is ``valid: false`` with
        ``engine: "unavailable"``.
        """
        return cast(dict[str, object], self._validate_tdd(xml.encode("utf-8")).to_dict())
