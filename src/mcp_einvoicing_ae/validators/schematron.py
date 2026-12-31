"""The rule sets this package runs, read from operator-supplied folders.

The PINT AE and Peppol AE TDD files are OpenPeppol material with no
redistribution grant, so this package ships none of them, compiled or not. The
operator unzips each official resource archive (version 1.0.5) and names the
folder in an environment variable:

- ``AE_PINT_BILLING_ARTEFACTS_DIR``: the PINT AE billing archive, holding
  ``trn-invoice/schematron/`` and ``trn-creditnote/schematron/``.
- ``AE_PINT_SELFBILLING_ARTEFACTS_DIR``: the PINT AE self-billing archive,
  same layout.
- ``AE_TDD_ARTEFACTS_DIR``: the TDD archive, holding
  ``trn-tdd/schematron/peppol-ae-tdd.xslt`` and ``common/peppol-tdd-1.0.0.xsd``.
- ``UBL_21_XSD_DIR``: the OASIS UBL 2.1 ``xsdrt`` folder (holding ``common/``),
  which the TDD schema imports.

The archives state no version, so a ``release.json`` such as
``{"version": "1.0.5"}`` in a folder is optional and is reported when present.
A missing folder or file gives the result ``unavailable``, never a pass.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from mcp_einvoicing_core.rules_loader import RuleLoader, load_rules, rules_file, rules_folder
from mcp_einvoicing_core.schematron import BaseStructuredValidator, XSDValidator

BILLING_DIR_ENV = "AE_PINT_BILLING_ARTEFACTS_DIR"
SELFBILLING_DIR_ENV = "AE_PINT_SELFBILLING_ARTEFACTS_DIR"
TDD_DIR_ENV = "AE_TDD_ARTEFACTS_DIR"
UBL_DIR_ENV = "UBL_21_XSD_DIR"

#: PINT AE release the serializer and the tests are built against.
PINT_AE_VERSION = "1.0.5"

#: The two Schematron files that together make a PINT AE invoice verdict.
PINT_RULE_SETS = ("PINT-UBL-validation-preprocessed", "PINT-jurisdiction-aligned-rules")

_UBL_URL = "https://docs.oasis-open.org/ubl/os-UBL-2.1/xsdrt/common/"
_UBL_COMMON = (
    "UBL-UnqualifiedDataTypes-2.1.xsd",
    "UBL-CommonBasicComponents-2.1.xsd",
    "UBL-CommonAggregateComponents-2.1.xsd",
    "UBL-CommonExtensionComponents-2.1.xsd",
)


def pint_loader(env: str, transaction: str, name: str) -> RuleLoader:
    """Loader of one PINT AE stylesheet; *transaction* is ``trn-invoice`` or ``trn-creditnote``."""

    def load() -> tuple[BaseStructuredValidator, str | None]:
        return load_rules(env, f"{transaction}/schematron/{name}.xslt", require_version=False)

    return load


def tdd_schematron() -> tuple[BaseStructuredValidator, str | None]:
    return load_rules(TDD_DIR_ENV, "trn-tdd/schematron/peppol-ae-tdd.xslt", require_version=False)


@lru_cache(maxsize=4)
def _xsd(path: Path, ubl_common: Path) -> BaseStructuredValidator:
    imports = {_UBL_URL + name: str(ubl_common / name) for name in _UBL_COMMON}
    return XSDValidator(path, known_imports=imports)


def tdd_xsd() -> tuple[BaseStructuredValidator, str | None]:
    path = rules_file(rules_folder(TDD_DIR_ENV), "common/peppol-tdd-1.0.0.xsd", TDD_DIR_ENV)
    ubl = rules_folder(UBL_DIR_ENV)
    for name in _UBL_COMMON:
        rules_file(ubl, f"common/{name}", UBL_DIR_ENV)
    return _xsd(path, ubl / "common"), None
