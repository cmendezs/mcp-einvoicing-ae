# mcp-einvoicing-ae 🇦🇪

[English](README.md) | [العربية](README.ar.md)

<!-- mcp-name: io.github.cmendezs/mcp-einvoicing-ae -->

[![PyPI version](https://badge.fury.io/py/mcp-einvoicing-ae.svg)](https://badge.fury.io/py/mcp-einvoicing-ae)
[![Python](https://img.shields.io/pypi/pyversions/mcp-einvoicing-ae.svg)](https://pypi.org/project/mcp-einvoicing-ae/)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://opensource.org/licenses/Apache-2.0) [![mcp-einvoicing-ae MCP server](https://glama.ai/mcp/servers/cmendezs/mcp-einvoicing-ae/badges/score.svg)](https://glama.ai/mcp/servers/cmendezs/mcp-einvoicing-ae)

---

## المقدمة

`mcp-einvoicing-ae` هو خادم [MCP (Model Context Protocol)](https://modelcontextprotocol.io)
يوفر أدوات للفوترة الإلكترونية في دولة الإمارات العربية المتحدة. وهو جزء من عائلة الخوادم
القُطرية `mcp-einvoicing-*`، وجميعها مبنية على
[`mcp-einvoicing-core`](https://github.com/cmendezs/mcp-einvoicing-core)، الذي يوفر محرك
التحقق المشترك، وتجريدات EN 16931، وأدوات شبكة Peppol.

تُنشئ الحزمة فواتير وإشعارات دائنة بصيغة PINT AE ووثائق بيانات الضريبة Peppol AE TDD، وتحلّل
الفواتير إلى النموذج نفسه، وتتحقق من النوعين بالقواعد الرسمية. ملفات القواعد غير مرفقة بالحزمة:
تنزّلها مرة واحدة وتحدّد مجلداتها (انظر [الإعداد](#الإعداد)). تستهدف الحزمة الإصدار 1.0.5 من PINT AE
وTDD.

## المعايير المدعومة

- **PINT AE (الفوترة)**: UBL 2.1، `CustomizationID: urn:peppol:pint:billing-1@ae-1`،
  `ProfileID: urn:peppol:bis:billing`. الإصدار 1.0.5.
- **PINT AE (الفوترة الذاتية)**: `CustomizationID: urn:peppol:pint:selfbilling-1@ae-1`،
  `ProfileID: urn:peppol:bis:selfbilling`. الإصدار 1.0.5.
- **وثيقة بيانات الضريبة Peppol AE TDD**: وثيقة الإبلاغ للزاوية الخامسة المرسَلة إلى الهيئة
  الاتحادية للضرائب، ولها مساحة اسم XML خاصة بها (`urn:peppol:schema:taxdata:1.0`). الإصدار 1.0.5.

البرنامج الإماراتي هو نموذج Peppol لامركزي بخمس زوايا يمر عبر مزودي خدمة معتمدين، ويضيف مسار
إبلاغ إلى السلطة الضريبية (وثيقة TDD) إلى التبادل رباعي الزوايا المعتاد. وفق مواصفة TDD BIS تنتقل
وثيقة TDD عبر شبكة Peppol نفسها المستخدمة للفاتورة، داخل غلاف SBDH يطابق فيه المُرسِل والمستلم
نقطتَي النهاية للطرفين المُبلِّغ والمستلِم. يبني هذا الخادم الوثيقة، وتتولى نقطة وصول Peppol لديك
إرسالها.

لا تُفحص الفاتورة المُولَّدة إلا عند تشغيل `validate_invoice_ae` عليها. المصادر والإصدارات:
[`specs/README.md`](specs/README.md).

## التثبيت

### المتطلبات

- Python ≥ 3.11
- [`mcp-einvoicing-core`](https://github.com/cmendezs/mcp-einvoicing-core) (يُثبَّت تلقائياً
  باعتباره اعتمادية)

### باستخدام `uvx` (الأسلوب المفضل)

```bash
uvx mcp-einvoicing-ae
```

### باستخدام `uv`

```bash
uv add mcp-einvoicing-ae
```

### من الشيفرة المصدرية

```bash
git clone https://github.com/cmendezs/mcp-einvoicing-ae.git
cd mcp-einvoicing-ae
uv sync --all-extras
```

## الإعداد

### متغيرات البيئة

| المتغير | مطلوب | القيمة الافتراضية | الوصف |
|---|---|---|---|
| `AE_PINT_BILLING_ARTEFACTS_DIR` | للتحقق من فواتير الفوترة | لا يوجد | موارد PINT AE للفوترة بعد فك ضغطها (تضم `trn-invoice/schematron/` و`trn-creditnote/schematron/`) |
| `AE_PINT_SELFBILLING_ARTEFACTS_DIR` | للتحقق من فواتير الفوترة الذاتية | لا يوجد | موارد PINT AE للفوترة الذاتية، بالبنية نفسها |
| `AE_TDD_ARTEFACTS_DIR` | للتحقق من وثيقة TDD | لا يوجد | موارد TDD بعد فك ضغطها (تضم `trn-tdd/schematron/` و`common/`) |
| `UBL_21_XSD_DIR` | للتحقق من وثيقة TDD | لا يوجد | مجلد `xsdrt` الخاص بمعيار OASIS UBL 2.1 (يضم `common/`) |
| `LOG_LEVEL` | لا | `INFO` | مستوى السجل: `DEBUG` أو `INFO` أو `WARNING` أو `ERROR` |

نزّل أرشيفَي موارد PINT AE وأرشيف TDD من [OpenPeppol](https://docs.peppol.eu/poac/ae/) وفك ضغط كل
منها في مجلد مستقل. لا تحمل هذه الملفات ترخيصاً بإعادة التوزيع، لذلك لا تتضمنها الحزمة. ويتطلب
تشغيلها الإضافة `xslt2` (`saxonche`). يؤدي غياب مجلد أو ملف أو الإضافة إلى نتيجة `valid: false` مع
`engine: "unavailable"`. لا يحتاج هذا الخادم إلى بيانات اعتماد. راجع [`.env.example`](.env.example).

## التكامل مع Claude Desktop

لاستخدام هذا الخادم مع Claude، أضف هذا الإعداد إلى ملف `claude_desktop_config.json`:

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

## التكامل مع Cursor

يدعم Cursor خوادم MCP عبر stdio. أضف الإعداد في:
- **عام** (جميع المشاريع): `~/.cursor/mcp.json`
- **المشروع** (هذا المستودع فقط): `.cursor/mcp.json`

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

أعد تحميل نافذة Cursor (`Ctrl+Shift+P` ثم *Reload Window*) لتطبيق التغييرات.

## التكامل مع Kiro

يدعم Kiro خوادم MCP عبر ملف إعداد مخصص. يتوفر مستويان:
- **عام** (جميع المشاريع): `~/.kiro/settings/mcp.json`
- **مساحة العمل** (هذا المستودع فقط): `.kiro/settings/mcp.json`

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

يُعاد تحميل الملف تلقائياً عند الحفظ. يمكنك أيضاً فتح الإعداد عبر لوحة الأوامر
(`Cmd+Shift+P` / `Ctrl+Shift+P`) ثم *MCP*.

## الأدوات المتاحة

| الأداة | الوصف |
|---|---|
| `generate_invoice_ae` | توليد فاتورة أو إشعار دائن بصيغة PINT AE (فوترة أو فوترة ذاتية) من بيانات مُهيكلة. ترفض الحقول غير المعروفة والمدخلات التي لا يمكن كتابتها. |
| `validate_invoice_ae` | التحقق من الفاتورة بالقواعد الرسمية PINT AE 1.0.5: قواعد PINT المشتركة وقواعد الولاية القضائية الإماراتية. |
| `generate_tdd_ae` | توليد وثيقة بيانات الضريبة Peppol AE (`pxs:TaxData`). ترفض الوثيقة غير المكتملة وتُعيد قائمة بالعناصر الناقصة. تبني الوثيقة فقط، وترسلها نقطة الوصول لديك. |
| `validate_tdd_ae` | التحقق من وثيقة TDD بمخطط XSD وقواعد Schematron الرسمية. |
| `parse_invoice_ae` | تحليل فاتورة أو إشعار دائن بصيغة PINT AE إلى قاموس مُهيكل، مع إعادة التحقق منه كنموذج `AEInvoice`. |

أهم قواعد مدخلات الفاتورة:

- الحقلان `document_uuid` و`profile_execution_id` (ثماني خانات) إلزاميان.
- يحتاج البائع إلى `vat_id` (رقم TRN من 15 رقماً) أو `tin` (10 أرقام). ويكون معرّف مشارك Peppol
  للطرف الإماراتي افتراضياً رقم TIN، أو أول 10 أرقام من رقم TRN.
- يحتاج الطرف الإماراتي إلى `line_one` و`city` ورمز الإمارة في `region`. يُقدَّم التسجيل القانوني في
  `legal_registration_id` و`legal_registration_type` و`legal_registration_authority` (والحقل
  `trade_license_number` اختصار للنوع `TL`).
- تحتاج العملة غير الدرهم إلى `exchange_rate` وإلى الإجماليات بالدرهم.

يتحقق النموذج فقط مما لا يمكنه كتابته، أما مطابقة الفاتورة فتحددها القواعد الرسمية.

البحث عن مشاركي شبكة Peppol (إضافة `register_peppol_tools` من المكتبة المشتركة، بمُحوِّل معرِّف
قائم على رقم TIN — النطاق `0235`، أول 10 أرقام من رقم TRN):

| الأداة | الوصف |
|---|---|
| `peppol_lookup_participant` | التحقق مما إذا كانت الجهة مسجَّلة على شبكة Peppol؛ تُعيد حالة التسجيل وأنواع المستندات المدعومة |
| `peppol_get_service_endpoint` | جلب نقطة نهاية AS4 لنوع مستند مشارك معيّن |
| `resolve_peppol_dns` | تشخيص DNS فقط (SML)، مستقل عن إمكانية الوصول إلى SMP |
| `peppol_send` | إرسال فاتورة UBL/CII عبر AS4 |

يُولَّد مرجع الأدوات في [`docs/TOOLS.md`](docs/TOOLS.md) من الخادم أثناء تشغيله:

```bash
uv run python scripts/gen_tool_reference.py
```

## البنية المعمارية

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

لا تضم هذه الحزمة سوى الإضافات الإماراتية. ووثيقة بيانات الضريبة نوع مستند Peppol مستقل بنطاق أسماء
خاص، ولذلك لها نموذجها ومُسلسِلها الخاصان.

## الحياد تجاه مقدّمي الخدمة

يُنفّذ هذا الخادم المعيار بنفسه: فهو يُنشئ المستند ويتحقق منه ويوقّعه محليًا. إنه ليس عميلًا
لمنصة فوترة تجارية، ومفاتيح التوقيع وبيانات الاعتماد الخاصة بك لا تغادر بنيتك التحتية أبدًا.

نقطة وصول Peppol مطلوبة لـ PINT AE / Peppol AE TDD، لكن أي نقطة وصول معتمدة تتحدث نفس بروتوكول
AS4، لذا فإن تغيير مزوّد الخدمة هو تغيير في الإعداد، وليس تغييرًا في الكود.

## المساهمة

راجع [CONTRIBUTING.md](CONTRIBUTING.md) للاطلاع على إعداد بيئة التطوير، وأوامر الاختبار
والتدقيق، وقائمة تحقق طلبات السحب. أما المشكلات الأمنية فتتبع مسار الإفصاح الخاص الموضح في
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

## الترخيص

هذا المشروع مرخَّص بموجب رخصة **Apache 2.0**، راجع [LICENSE](LICENSE) للتفاصيل. للاطلاع على
السجل الكامل للإصدارات، راجع [CHANGELOG.md](CHANGELOG.md).
