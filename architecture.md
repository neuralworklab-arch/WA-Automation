# System Architecture — WhatsApp Message Automation System (Dual Mode)

## 1. High-Level Overview

The application follows a **layered, modular architecture** separating presentation (`src/dashboard/`), campaign orchestration (`src/campaigns/`), domain services (`src/contacts/`, `src/messaging/`), pluggable senders (`src/senders/`), persistence (`src/db/`), and cross-cutting security/config/logging (`src/core/`, `src/config/`).

Both sending channels implement the shared **`BaseSender`** abstract interface (`src/senders/base.py`), ensuring Mode A (Official Meta WhatsApp Cloud API) and Mode B (Playwright WhatsApp Web) stay completely decoupled and independently configurable.

```mermaid
flowchart TD
    UI["Streamlit Dashboard (app.py + src/dashboard/pages/)"]
    WH["Webhook Listener (webhook_server.py)"]

    subgraph Core["Core & Configuration"]
        CFG["src/config/settings.py + pricing_defaults.json"]
        SEC["src/core/security.py (Fernet, Masking, Upload Check)"]
        LOG["src/core/logging_setup.py (Redaction Filter)"]
        MOD["src/core/models.py (Pydantic Domain Models)"]
    end

    subgraph Domain["Domain Services"]
        EXL["src/contacts/excel_processor.py"]
        VAL["src/contacts/validator.py (phonenumbers)"]
        OPT["src/contacts/opt_out.py"]
        TPL["src/messaging/templates.py"]
        PER["src/messaging/personalization.py"]
        LNK["src/messaging/links.py"]
        CST["src/messaging/cost_estimator.py"]
    end

    subgraph Orch["Campaign Orchestration"]
        MGR["src/campaigns/manager.py"]
        REP["src/campaigns/reporter.py (CSV / XLSX)"]
    end

    subgraph Senders["Pluggable Sender Layer (BaseSender)"]
        BASE["BaseSender Interface"]
        META["MetaCloudAPISender (HTTPX)"]
        PW["PlaywrightWhatsAppSender (Chromium)"]
    end

    subgraph Persist["Persistence (SQLite + SQLAlchemy 2.x)"]
        DB["src/db/database.py + models.py + repository.py"]
        SQL["data/wa_automation.db (WAL)"]
    end

    UI --> Domain
    UI --> MGR
    UI --> REP
    UI --> Senders
    MGR --> PER
    MGR --> LNK
    MGR --> CST
    MGR --> OPT
    MGR --> BASE
    MGR --> DB
    META -.implements.-> BASE
    PW -.implements.-> BASE
    WH --> DB
    DB --> SQL
    META --> CFG
    META --> SEC
    PW --> SEC
    Domain --> MOD
    UI --> LOG
```

## 2. Campaign Execution & Safety Flow

```mermaid
sequenceDiagram
    actor User
    participant UI as Streamlit Composer
    participant CM as CampaignManager
    participant DB as SQLite Repository
    participant Sender as BaseSender (Meta or Playwright)
    participant WH as Webhook Server

    User->>UI: Review Pre-Send Summary & check Consent + Confirmation
    UI->>CM: execute_campaign(pre_send_confirmed=True, consent_confirmed=True)
    CM->>DB: Load live opt-out suppression set
    loop For each valid unique contact
        CM->>DB: Lookup idempotency_key = SHA256(campaign_uid::e164)
        alt Record already exists (including unverified)
            CM-->>CM: Skip to prevent duplicate send / blind retry
        else Fresh recipient
            CM->>DB: Re-check opt-out & opt-in status
            CM->>CM: Personalize & check placeholders/defaults
            CM->>Sender: send_message(SendRequest)
            Sender-->>CM: SendResult(status, evidence, provider_id)
            CM->>DB: Persist MessageRecord (unique idempotency_key)
        end
    end
    opt Mode A (Meta Cloud API)
        WH->>WH: Verify X-Hub-Signature-256 (HMAC-SHA256)
        WH->>DB: Record webhook_event & advance status (sent -> delivered -> read)
    end
```

## 3. Module Responsibilities

| Package / Module | Responsibility |
|---|---|
| `src/config/settings.py` | Loads `.env` via Pydantic Settings, merges Fernet-encrypted local Meta credentials, loads India pricing defaults. |
| `src/core/security.py` | Token/secret masking, phone masking, log redaction, `.xlsx` magic-byte & size validation, CSV/Excel formula injection neutralization, Fernet credential store (`0600`). |
| `src/core/logging_setup.py` | Rotating file + console logging with `SensitiveDataFilter` preventing secret or raw phone leakage. |
| `src/core/models.py` | Strongly typed Pydantic domain contracts (`SendingMode`, `MessageStatus`, `ContactRecord`, `ExcelValidationReport`, `CostEstimate`, `PreSendSummary`, `SendRequest`, `SendResult`). |
| `src/db/schema.sql` & `src/db/models.py` | Relational SQLite schema (WAL + foreign keys): `contacts`, `opt_outs`, `message_templates`, `campaigns`, `message_records`, `webhook_events`, `app_settings`. |
| `src/db/repository.py` | Clean data access layer including non-regressive webhook status updates and aggregate KPI queries. |
| `src/contacts/excel_processor.py` | Reads `.xlsx` via `openpyxl` preserving phone numbers strictly as strings and normalizing dynamic headers. |
| `src/contacts/validator.py` | Validates international numbers via `phonenumbers`, detects duplicates/invalid rows/empty cells, enforces opt-outs. |
| `src/contacts/opt_out.py` | Global suppression list management. |
| `src/messaging/templates.py` | Local template CRUD and Meta approved template synchronization. |
| `src/messaging/personalization.py` | Parses `{placeholder}`, detects unknown/missing keys, applies defaults, formats Indian amounts & dates, maps Meta `{{1}}..{{N}}` parameters. |
| `src/messaging/links.py` | Validates `https://chat.whatsapp.com/...` and `https://whatsapp.com/channel/...` syntax with explicit active-status disclaimer. |
| `src/messaging/cost_estimator.py` | Calculates Meta India INR costs (categories, GST, free allowances, volume tiers, BSP fees) and 100/1k/10k matrix. |
| `src/senders/base.py` | Common `BaseSender` abstract contract. |
| `src/senders/meta_client.py` | Official Meta Graph API HTTPX client: validation, template retrieval, 24h window enforcement, rate/limit handling, message submission. |
| `src/senders/webhook.py` | GET challenge verification, POST HMAC-SHA256 verification, status ingestion, stdlib `ThreadingHTTPServer`. |
| `src/senders/playwright_sender.py` | Chromium persistent-context QR auth, connection checks, cooperative cancellation, real message submission, session deletion. |
| `src/campaigns/manager.py` | Pre-send summary generation, consent gate, live opt-out re-check, SHA-256 idempotency, safe status persistence. |
| `src/campaigns/reporter.py` | Formula-safe CSV and Excel (`.xlsx`) campaign report exports. |
| `src/dashboard/` | 9 modular Streamlit pages with accessible CSS styling and zero business logic leakage. |

## 4. Database Design Highlights

- **WAL Mode + Foreign Keys:** Enabled on every SQLite connection for safe concurrent dashboard + webhook writes.
- **Unique Idempotency Key:** `message_records.idempotency_key` (`UNIQUE`) guarantees at-most-once attempt per `(campaign_uid, recipient_e164)`.
- **Verified Evidence Separation:** `status_evidence` explicitly records whether a status came from `meta_api_accepted`, `verified_webhook:delivered`, `playwright_enter_pressed`, etc. Delivery/read counts never increase without verified webhook evidence.
- **Non-Regressive Status Ordering:** Out-of-order webhooks cannot downgrade a verified `read` status back to `sent`.

## 5. Security & Privacy Architecture

1. **Zero Secret Leakage:** Access tokens and app secrets use `type="password"` inputs, `mask_secret()` in UI, and `SensitiveDataFilter` in logging.
2. **Encrypted Local Store:** UI-saved Meta credentials persist in `data/credentials.enc` encrypted with Fernet (`AES-128-CBC + HMAC-SHA256`), key stored in `data/.secret.key`, both `chmod 0600` and excluded from Git.
3. **Webhook Integrity:** Incoming Meta POST events are rejected with `403` unless `X-Hub-Signature-256` passes constant-time HMAC-SHA256 validation.
4. **Upload & Export Safety:** Uploads are verified for `.xlsx` extension, size cap (10 MB), and OOXML ZIP magic bytes (`PK\x03\x04`). Exports neutralize spreadsheet formula injection prefixes (`=`, `+`, `-`, `@`).
5. **No Automatic Actions:** Startup never sends messages or switches modes automatically.
