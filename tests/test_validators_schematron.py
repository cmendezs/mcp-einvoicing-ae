"""Rule folders: a missing folder or file is unavailable, never a pass."""

from __future__ import annotations

import pytest
from mcp_einvoicing_core.rules_loader import RulesUnavailableError, run_rule_set

from mcp_einvoicing_ae.validators import schematron


@pytest.fixture(autouse=True)
def _no_folders(monkeypatch: pytest.MonkeyPatch) -> None:
    for env in (
        schematron.BILLING_DIR_ENV,
        schematron.SELFBILLING_DIR_ENV,
        schematron.TDD_DIR_ENV,
        schematron.UBL_DIR_ENV,
    ):
        monkeypatch.delenv(env, raising=False)


@pytest.mark.parametrize("name", schematron.PINT_RULE_SETS)
def test_unset_folder_is_unavailable(name: str) -> None:
    loader = schematron.pint_loader(schematron.BILLING_DIR_ENV, "trn-invoice", name)
    run = run_rule_set(name, loader, b"<x/>")
    assert run.engine == "unavailable"
    assert run.passed is None
    assert schematron.BILLING_DIR_ENV in (run.reason or "")


def test_tdd_loaders_need_their_folders() -> None:
    with pytest.raises(RulesUnavailableError):
        schematron.tdd_schematron()
    with pytest.raises(RulesUnavailableError):
        schematron.tdd_xsd()


def test_missing_file_is_unavailable(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(schematron.BILLING_DIR_ENV, str(tmp_path))
    run = run_rule_set(
        "pint",
        schematron.pint_loader(schematron.BILLING_DIR_ENV, "trn-invoice", "absent"),
        b"<x/>",
    )
    assert run.engine == "unavailable"
