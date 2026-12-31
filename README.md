# mcp-einvoicing-ae 🇦🇪

[English](README.md) | [العربية](README.ar.md)

<!-- mcp-name: io.github.cmendezs/mcp-einvoicing-ae -->

[![PyPI version](https://badge.fury.io/py/mcp-einvoicing-ae.svg)](https://badge.fury.io/py/mcp-einvoicing-ae)
[![Python](https://img.shields.io/pypi/pyversions/mcp-einvoicing-ae.svg)](https://pypi.org/project/mcp-einvoicing-ae/)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0) [![mcp-einvoicing-ae MCP server](https://glama.ai/mcp/servers/cmendezs/mcp-einvoicing-ae/badges/score.svg)](https://glama.ai/mcp/servers/cmendezs/mcp-einvoicing-ae)

---

## Introduction

`mcp-einvoicing-ae` is an [MCP (Model Context Protocol)](https://modelcontextprotocol.io) server
that exposes tools for United Arab Emirates electronic invoicing. It is part of the
`mcp-einvoicing-*` family of country-specific servers, all built on
[`mcp-einvoicing-core`](https://github.com/cmendezs/mcp-einvoicing-core), which provides the
shared validation engine, EN 16931 abstractions, and Peppol network utilities.

It builds PINT AE invoices and credit notes and Peppol AE Tax Data Documents, parses invoices
back into the same model, and validates both with the official rules. Those rule files are not
shipped with the package: you download them once and name their folders (see
[Configuration](#configuration)). The package targets PINT AE and TDD version 1.0.5.

## Supported standards

- **PINT AE (billing)**: UBL 2.1, `CustomizationID: urn:peppol:pint:billing-1@ae-1`,
  `ProfileID: urn:peppol:bis:billing`. Version 1.0.5.
- **PINT AE (self-billing)**: `CustomizationID: urn:peppol:pint:selfbilling-1@ae-1`,
  `ProfileID: urn:peppol:bis:selfbilling`. Version 1.0.5.
- **Peppol AE TDD** (Tax Data Document): the 5th-corner reporting document sent to the FTA, with
  its own XML namespace (`urn:peppol:schema:taxdata:1.0`). Version 1.0.5.

The UAE programme is a decentralized Peppol **5-corner** model routed through Accredited Service
Providers, adding a tax-authority reporting leg (the TDD) to the usual 4-corner exchange. Per the
TDD BIS, the TDD travels over the same Peppol network as the invoice, enveloped in an SBDH whose
Sender and Receiver match its reporting and receiving party endpoints. This server builds the
document; your Peppol access point transmits it.

A generated invoice is checked only when you run `validate_invoice_ae` on it. Sources and
versions: [`specs/README.md`](specs/README.md).

## Installation

### Requirements

- Python ≥ 3.11
- [`mcp-einvoicing-core`](https://github.com/cmendezs/mcp-einvoicing-core) (installed
  automatically as a dependency)

### Using `uvx` (recommended)

```bash
uvx mcp-einvoicing-ae
```

### Using `uv`

```bash
uv add mcp-einvoicing-ae
```

### From source

```bash
git clone https://github.com/cmendezs/mcp-einvoicing-ae.git
cd mcp-einvoicing-ae
uv sync --all-extras
```

## Configuration

### Environment variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `AE_PINT_BILLING_ARTEFACTS_DIR` | To validate billing invoices | none | The unzipped PINT AE billing resources (holds `trn-invoice/schematron/` and `trn-creditnote/schematron/`) |
| `AE_PINT_SELFBILLING_ARTEFACTS_DIR` | To validate self-billed invoices | none | The unzipped PINT AE self-billing resources, same layout |
| `AE_TDD_ARTEFACTS_DIR` | To validate a TDD | none | The unzipped TDD resources (holds `trn-tdd/schematron/` and `common/`) |
| `UBL_21_XSD_DIR` | To validate a TDD | none | The OASIS UBL 2.1 `xsdrt` folder (holds `common/`) |
| `LOG_LEVEL` | No | `INFO` | Logging level: `DEBUG`, `INFO`, `WARNING`, or `ERROR` |

Download the PINT AE and TDD resource archives from
[OpenPeppol](https://docs.peppol.eu/poac/ae/) and unzip each into its own folder. They carry no
redistribution licence, so this package does not include them. Running them needs the `xslt2`
extra (`saxonche`). A missing folder, file or extra gives `valid: false` with
`engine: "unavailable"`. This server needs no credentials. See [`.env.example`](.env.example).

## Claude Desktop integration

To use this server with Claude, add this configuration to your `claude_desktop_config.json` file:

```json
{
  "mcpServers": {
    "einvoicing-ae": {
      "command": "uvx",
      "args": ["mcp-einvoicing-ae[xslt2]"],
      "env": {
        "AE_PINT_BILLING_ARTEFACTS_DIR": "/path/to/pint-ae-billing",
        "AE_PINT_SELFBILLING_ARTEFACTS_DIR": "/path/to/pint-ae-selfbilling",
        "AE_TDD_ARTEFACTS_DIR": "/path/to/pint-ae-tdd",
        "UBL_21_XSD_DIR": "/path/to/ubl-2.1/xsdrt"
      }
    }
  }
}
```

## Cursor integration

Cursor supports MCP servers via stdio. Add the configuration in:
- **Global** (all projects): `~/.cursor/mcp.json`
- **Project** (this repository only): `.cursor/mcp.json`

```json
{
  "mcpServers": {
    "einvoicing-ae": {
      "command": "uvx",
      "args": ["mcp-einvoicing-ae[xslt2]"],
      "env": {
        "AE_PINT_BILLING_ARTEFACTS_DIR": "/path/to/pint-ae-billing",
        "AE_PINT_SELFBILLING_ARTEFACTS_DIR": "/path/to/pint-ae-selfbilling",
        "AE_TDD_ARTEFACTS_DIR": "/path/to/pint-ae-tdd",
        "UBL_21_XSD_DIR": "/path/to/ubl-2.1/xsdrt"
      }
    }
  }
}
```

Reload the Cursor window (`Ctrl+Shift+P` then *Reload Window*) to apply the changes.

## Kiro integration

Kiro supports MCP servers via its dedicated configuration file. Two levels are available:
- **Global** (all projects): `~/.kiro/settings/mcp.json`
- **Workspace** (this repository only): `.kiro/settings/mcp.json`

```json
{
  "mcpServers": {
    "einvoicing-ae": {
      "command": "uvx",
      "args": ["mcp-einvoicing-ae[xslt2]"],
      "env": {
        "AE_PINT_BILLING_ARTEFACTS_DIR": "/path/to/pint-ae-billing",
        "AE_PINT_SELFBILLING_ARTEFACTS_DIR": "/path/to/pint-ae-selfbilling",
        "AE_TDD_ARTEFACTS_DIR": "/path/to/pint-ae-tdd",
        "UBL_21_XSD_DIR": "/path/to/ubl-2.1/xsdrt"
      },
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

The file is automatically reloaded on save. You can also open the config via the command palette (`Cmd+Shift+P` / `Ctrl+Shift+P`) then *MCP*.

## Available tools

| Tool | Description |
|---|---|
| `generate_invoice_ae` | Generate a PINT AE invoice or credit note (billing or self-billing) from structured data. Refuses unknown fields and input it cannot write. |
| `validate_invoice_ae` | Validate an invoice with the official PINT AE 1.0.5 rules: the shared PINT rules and the AE jurisdiction rules. |
| `generate_tdd_ae` | Generate a Peppol AE Tax Data Document (`pxs:TaxData`). Rejects an incomplete document with the list of missing items. Builds only; your access point transmits it. |
| `validate_tdd_ae` | Validate a TDD with the official XSD and Schematron. |
| `parse_invoice_ae` | Parse a PINT AE invoice or credit note into a structured dict, re-validated as `AEInvoice`. |

Main invoice input rules:

- `document_uuid` and the eight-flag `profile_execution_id` are required.
- The seller needs `vat_id` (15-digit TRN) or `tin` (10 digits). A UAE party's Peppol
  participant ID defaults to its TIN, or the first 10 digits of its TRN.
- UAE parties need `line_one`, `city` and the emirate code in `region`. Give the legal
  registration as `legal_registration_id`, `legal_registration_type` and
  `legal_registration_authority` (`trade_license_number` is a shortcut for type `TL`).
- A currency other than AED needs `exchange_rate`, and the AED totals.

The model checks only what it cannot write; the official rules decide whether the invoice
conforms.

Peppol participant lookup (core's `register_peppol_tools` plugin, TIN-based id adapter — scheme
`0235`, first 10 digits of the TRN):

| Tool | Description |
|---|---|
| `peppol_lookup_participant` | Check whether a business is registered on the Peppol network; returns registration status and supported document types |
| `peppol_get_service_endpoint` | Fetch the AS4 endpoint for a participant's document type |
| `resolve_peppol_dns` | DNS-only (SML) diagnostic, independent of SMP reachability |
| `peppol_send` | Transmit a UBL/CII invoice via AS4 |

The tool reference in [`docs/TOOLS.md`](docs/TOOLS.md) is generated from the running server:

```bash
uv run python scripts/gen_tool_reference.py
```

## Architecture

```
mcp-einvoicing-core
├── EN16931PintInvoice / Party / Line     ← AEInvoice, AEParty, AEInvoiceLine (models/)
├── EN16931ExtendedUBLSerializer / Parser ← AEUBLSerializer, AEUBLParser (wire_formats.py)
├── BaseDocumentGenerator / Validator     ← tools/generation.py, tools/validation.py
├── rules_loader                          ← runs your rule folders (validators/schematron.py)
├── TaxIdentifier.validate_ae_trn         ← AEParty.vat_id
└── Peppol plugin (register_peppol_tools) ← participant lookup, AS4 send

Package-local
└── AETaxDataDocument + AETDDSerializer   ← Tax Data Document (models/tdd.py, tdd_wire_format.py)
```

Only the UAE additions live in this package. The Tax Data Document is a separate Peppol document
type with its own namespace, so it has its own model and serializer.

## Vendor neutrality

This server implements the standard itself: it builds, validates, and signs the document
locally. It is not a client for a commercial invoicing platform, and your signing keys and
credentials never leave your own infrastructure.

A Peppol access point is required for PINT AE / Peppol AE TDD, but any accredited access point
speaks the same AS4 profile, so switching providers is a configuration change, not a code
change.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, the test and lint commands, and
the pull request checklist. Security issues follow the private disclosure process in
[SECURITY.md](SECURITY.md).

## Other e-invoicing MCP servers

| Country | Server |
|---------|--------|
| 🌍 Global | [mcp-einvoicing-core](https://github.com/cmendezs/mcp-einvoicing-core) |
| 🇧🇪 Belgium | [mcp-einvoicing-be](https://github.com/cmendezs/mcp-einvoicing-be) |
| 🇧🇷 Brazil | [mcp-nfe-br](https://github.com/cmendezs/mcp-nfe-br) |
| 🇭🇷 Croatia | [mcp-eracun-hr](https://github.com/cmendezs/mcp-eracun-hr) |
| 🇫🇷 France | [mcp-facture-electronique-fr](https://github.com/cmendezs/mcp-facture-electronique-fr) |
| 🇩🇪 Germany | [mcp-einvoicing-de](https://github.com/cmendezs/mcp-einvoicing-de) |
| 🇬🇷 Greece | [mcp-mydata-gr](https://github.com/cmendezs/mcp-mydata-gr) |
| 🇮🇳 India | [mcp-einvoicing-in](https://github.com/cmendezs/mcp-einvoicing-in) |
| 🇮🇹 Italy | [mcp-fattura-elettronica-it](https://github.com/cmendezs/mcp-fattura-elettronica-it) |
| 🇲🇽 Mexico | [mcp-cfdi-mx](https://github.com/cmendezs/mcp-cfdi-mx) |
| 🇴🇲 Oman | [mcp-fawtara-om](https://github.com/cmendezs/mcp-fawtara-om) |
| 🇵🇱 Poland | [mcp-ksef-pl](https://github.com/cmendezs/mcp-ksef-pl) |
| 🇷🇴 Romania | [mcp-efactura-ro](https://github.com/cmendezs/mcp-efactura-ro) |
| 🇸🇦 Saudi Arabia | [mcp-zatca-sa](https://github.com/cmendezs/mcp-zatca-sa) |
| 🇸🇬 Singapore | [mcp-invoicenow-sg](https://github.com/cmendezs/mcp-invoicenow-sg) |
| 🇸🇰 Slovakia | [mcp-elektronicka-faktura-sk](https://github.com/cmendezs/mcp-elektronicka-faktura-sk) |
| 🇪🇸 Spain | [mcp-facturacion-electronica-es](https://github.com/cmendezs/mcp-facturacion-electronica-es) |
| 🇦🇪 United Arab Emirates | [mcp-einvoicing-ae](https://github.com/cmendezs/mcp-einvoicing-ae) |

## License

This project is licensed under the **Apache 2.0** license — see [LICENSE](LICENSE) for details. For the full version history, see [CHANGELOG.md](CHANGELOG.md).
