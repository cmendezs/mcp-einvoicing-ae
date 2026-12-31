# Release Process for mcp-einvoicing-ae

This document describes how to release a new version of `mcp-einvoicing-ae` to PyPI and the official MCP registry.

## One-Time Setup Requirements

**PyPI Trusted Publishing:**
PyPI publishing is fully automated via OIDC (no token stored). The Trusted Publisher is configured on PyPI under `cmendezs/mcp-einvoicing-ae`, workflow `publish.yml`, environment `pypi`. No `.env` or secret needed.

**MCP Publisher CLI:**
Binary installed at `~/.local/bin/mcp-publisher` (already in `PATH`). To update:
```bash
curl -L "https://github.com/modelcontextprotocol/registry/releases/latest/download/mcp-publisher_darwin_arm64.tar.gz" \
  | tar xzf - -C ~/.local/bin/
```

**MCP Registry Authentication:**
Authenticate once with GitHub (device flow):
```bash
mcp-publisher login github
```

## Release Steps

**Step 1 — Version bump:** update `version` in `pyproject.toml` and `server.json` (top-level and `packages[].version`).

**Step 2 — Commit, tag and push:**
```bash
git add pyproject.toml server.json
git commit -m "release: v0.1.0 — {summary}"
git push origin main
git tag v0.1.0
git push origin v0.1.0
```
GitHub Actions publishes to PyPI automatically on tag push.

**Step 3 — MCP registry:**
```bash
mcp-publisher publish
```

## Changelog

Release notes live in [`CHANGELOG.md`](CHANGELOG.md) (Keep a Changelog + SemVer).
Update the `[Unreleased]` section there as part of each change; on release, move
those entries under the new version heading.

---

## Release history

### v0.6.0 - 2026-12-31

PINT AE and Peppol AE TDD 1.0.5. Validation runs the official rules from folders the operator supplies, and reports `unavailable` without them. No OpenPeppol file is shipped. Breaking changes to invoice and TDD input: see the changelog. `mcp-einvoicing-core` floor pin raised to `>=1.44.1,<2.0.0`. Full changelog: [`CHANGELOG.md`](CHANGELOG.md).

### v0.5.0 - 2026-11-30

`AEParty.tin` (10-digit TIN, IBT-032) added for sellers that are not VAT-registered, emitted as a second `PartyTaxScheme` with `TaxScheme/ID` `TIN`. Breaking: `AEParty.vat_id` is now optional, and one of `vat_id` or `tin` is required. Reference documents moved to UAE Electronic Invoicing Guidelines V2.1. `mcp-einvoicing-core` floor pin raised to `>=1.37.0,<2.0.0`. Full changelog: [`CHANGELOG.md`](CHANGELOG.md).

### v0.3.5 - 2026-09-12

Lower-bound pin on `mcp-einvoicing-core` raised to `>=1.34.1` (was `>=1.32.0`). This package's own CI now runs `CHECK_PUBLIC_HYGIENE`, the pre-publish audit check that blocks accidental citations of the private orchestration repo. Full changelog: [`CHANGELOG.md`](CHANGELOG.md).

### v0.3.4 - 2026-09-09

Core audit Step 3 item 3 (CORE-6): dropped the package-local `_build_party` override in
favor of core's new opt-in `_get_party_legal_entity_company_id` hook (core v1.32.0). Pure
internal refactor, output byte-identical. `mcp-einvoicing-core` floor pin bumped to
`>=1.32.0,<2.0.0`. Full changelog: [`CHANGELOG.md`](CHANGELOG.md).

### v0.3.2 - 2026-09-06

Fixes AE-SC-1: `__version__` in `src/mcp_einvoicing_ae/__init__.py` had drifted to `"0.1.0"`
while `pyproject.toml`/`server.json` advanced to `0.3.1`, masked by a hardcoded literal in
`tests/test_ae_scaffold.py`. `__version__` bumped to `0.3.2`; new `tests/test_metadata.py`
reads `pyproject.toml`/`server.json` directly instead of asserting a literal. Full changelog:
[`CHANGELOG.md`](CHANGELOG.md).

### v0.3.0 - 2026-08-29

Resolves the BLOCKING and now-actionable findings from the first AE compliance audit.
AE-SC-1 (BLOCKING): generated invoices now emit all
unconditionally-mandatory PINT AE elements (`cbc:UUID`, `cbc:ProfileExecutionID`, per-line
`cac:ItemPriceExtension`) via `mcp-einvoicing-core` v1.25.0 plus a new `AEUBLSerializer`.
AE-TC-1: the 5.00% standard VAT rate is now enforced by a model validator. AE-SC-3:
`trade_license_number` round-trips through both generation and parsing. AE-LC-2: Peppol
participant lookup registered. AE-LC-1 (partial): OASIS UBL 2.1 base schemas vendored. AE-AG-1:
audit gate scan-list bug fixed and `_INTENTIONAL_OVERRIDES` populated (0 blocking / 0 warnings,
down from 142). Core pin bumped to `>=1.25.0,<2.0.0`. Full changelog: [`CHANGELOG.md`](CHANGELOG.md).

### v0.2.0 - 2026-08-28

Removed five unlicensed bundled OpenPeppol-derived Schematron/XSD artifacts (`pint-ubl-billing.xslt`,
`pint-ubl-selfbilling.xslt`, `pint-jurisdiction-ae.xslt`, `peppol-ae-tdd.xslt`,
`peppol-tdd-1.0.0.xsd`) shipped in v0.1.0's wheel — no confirmed redistribution rights, the same gap
identified for `mcp-einvoicing-be`/`mcp-ksef-pl`'s Peppol overlay and already fixed for
`mcp-invoicenow-sg` v0.2.0. v0.1.0's own docstrings had argued the licensing blocker was "moot" here because the
files were user-supplied rather than fetched — that reasoning was wrong; being user-supplied only
avoids autonomous fetching, it does not confer redistribution rights. `validate_invoice_ae` now
runs core's shared `en16931_base_schematron_validator()` (same artifact `mcp-einvoicing-be`
v0.8.0 / `mcp-ksef-pl` v0.6.0 consume) — a real, licensing-clean improvement for AE since its tax
category codes are already UNCL5305-derived and its `TaxScheme/ID` is already `"VAT"`, unlike
`mcp-invoicenow-sg`'s blocked GST crosswalk. `BR-CO-09` is a known, permanent false positive for
AE's non-EU TRN identifiers and is disclosed via `EN16931_BASE_KNOWN_LIMITATIONS_WARNING` on
every result rather than filtered out. `validate_tdd_ae` now always returns an explicit
`engine="unavailable"` result — no substitute exists for the removed TDD Schematron/XSD, and core
provides no TDD validation capability. Full changelog: [`CHANGELOG.md`](CHANGELOG.md).

### v0.1.0 - 2026-08-27 (first release)

The three gates that previously blocked
this release are now closed:

1. PINT AE publication status confirmed 2026-08-26.
2. `specs/README.md`'s `[NEED:]` rows were resolved editorially: the base OASIS UBL 2.1 XSD and
   the TDD transport channel are tracked as deferred, non-blocking open items (neither affects
   what ships in v0.1.0); the OpenPeppol jurisdiction-registry page is documented as strong,
   not yet independently confirmed, evidence. `audit/audit_vs_core.py --fail-on blocking`
   passes.
3. `AEInvoice`/`AEParty`/`AETaxDataDocument` models, four bundled Schematron validators, and the
   `generate_invoice_ae`/`validate_invoice_ae`/`validate_tdd_ae`/`parse_invoice_ae` MCP tools
   are implemented and registered.

The PyPI pending publisher was registered before the `v0.1.0` tag push, so OIDC authenticated
correctly on the first release.

---

## Notes

- The MCP registry does **not** sync automatically with PyPI or GitHub — step 3 is required for every release.
- The `server.json` description field must be **≤ 100 characters**.
- PyPI rejects re-uploads of the same version — always bump before tagging.
- Publishing without a passing audit gate is prohibited. `publish.yml` enforces this.
