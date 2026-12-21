<div align="center">

# WhatsApp Message Automation System (Dual Mode)

**A modular, security-first, compliance-ready WhatsApp messaging platform built with Python 3.12, Streamlit, Playwright, and the Official Meta WhatsApp Cloud API.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.40+-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-Chromium-2EAD33?style=for-the-badge&logo=playwright&logoColor=white)
![Meta Cloud API](https://img.shields.io/badge/Meta_Cloud_API-v27.0-0668E1?style=for-the-badge&logo=meta&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.x_/_SQLite-D71F00?style=for-the-badge&logo=sqlite&logoColor=white)
![Pytest](https://img.shields.io/badge/Tests-32_Passed-22C55E?style=for-the-badge&logo=pytest&logoColor=white)

> **Compliance Notice:** Zero Selenium · Zero mock demo mode · Zero simulated sends · Zero fabricated delivery statistics · Zero anti-detection or ban-bypass features. Designed strictly for **explicitly consenting recipients**.

</div>

---

## Table of Contents

- [Why This Project Stands Out](#why-this-project-stands-out)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
  - [Component Flow Diagram](#component-flow-diagram)
  - [Campaign Execution & Reliability Flow](#campaign-execution--reliability-flow)
  - [Tech Stack](#tech-stack)
  - [Project Structure](#project-structure)
- [Engineering Highlights (Real Problems Solved)](#engineering-highlights-real-problems-solved)
- [India Messaging Cost Snapshot (Mode B)](#india-messaging-cost-snapshot-mode-b)
- [Quick Start — macOS Apple Silicon (M1–M4)](#quick-start--macos-apple-silicon-m1m4)
- [Meta Cloud API Setup (Mode B)](#meta-cloud-api-setup-mode-b)
- [Security & Privacy Controls](#security--privacy-controls)
- [Testing & Verification Scope](#testing--verification-scope)
- [Documentation Index](#documentation-index)

---

## Why This Project Stands Out

Unlike simple single-script WhatsApp senders, this system is architected like a **production-grade software product**:

- **Dual-Mode Pluggable Architecture:** Both sending channels implement a common abstract [`BaseSender`](src/senders/base.py) contract and stay 100% independent.
- **Safety by Default:** Mandatory consent check, global opt-out suppression, explicit pre-send confirmation, and locked sending until channels pass live validation.
- **At-Most-Once Send Protection:** Deterministic **SHA-256 `(campaign_uid, recipient_e164)`** idempotency keys + `sending` pre-commit state prevent duplicate messages and blind retries on uncertain outcomes.
- **Honest Status Evidence:** Never fabricates `Delivered` or `Read` metrics — statuses reflect verified evidence (Meta HMAC-verified webhooks or WhatsApp Web check indicators).
- **Modern SaaS Dashboard:** Custom Dark (`#0D1117`) and Light (`#F8FAFC`) themes inspired by Linear/Vercel across 9 focused pages.

---

## Key Features

| Area | Capabilities |
|---|---|
| **Mode A — Playwright WhatsApp Web *(Default)*** | Persistent Chromium browser via a **dedicated single-thread worker** (`queue` + `Future`), QR login, saved-session restoration (`chmod 0700`, Git-ignored), live read-only status verification, cooperative cancellation, secure logout & session deletion, clear unofficial-automation warnings, and post-login navigation CTAs. Works completely without Meta API credentials. |
| **Mode B — Official Meta Cloud API *(Optional)*** | Graph API `v27.0` client over **HTTPX**, validation-gated sending, approved template retrieval, Excel-to-template variable mapping (`{{1}}..{{N}}`), 24-hour customer service window enforcement, rate-limit/pacing handling, graceful missing-credential warnings, and standalone **HMAC-SHA256 verified webhook listener**. |
| **Excel & Contact Management** | Strict **string-preserving** `.xlsx` parsing via `openpyxl` (no float/scientific-notation corruption), dynamic column detection, `phonenumbers` E.164 international validation, duplicate/invalid/empty-value reports, manual entry, opt-in metadata, and global opt-out suppression. |
| **Personalization & Links** | Reusable local template CRUD, dynamic `{placeholder}` detection, unknown/missing placeholder checks, configurable defaults, skip-incomplete mode, Indian amount grouping (`1,25,000`), clean date formatting, and WhatsApp group/channel URL format validation (explicitly distinguished from live-link verification). |
| **Cost Estimation Engine** | Verified India (`+91`) INR rate card with official source URL & effective date (`2026-10-01`), GST (`18%`), 1,000/month free Service reply allowance, Free Entry Point support, configurable BSP fees & volume tiers, **100 / 1,000 / 10,000** Marketing vs Utility matrix, and transparent Playwright infra/risk disclosures. |
| **Dashboard & Reports** | 9 responsive pages (**Overview**, **WhatsApp Connection**, **Contacts**, **Message Templates**, **Message Composer**, **Cost Calculator**, **Campaign History**, **Opt-Out Management**, **Settings**), 8-step workflow stepper, WhatsApp-style outgoing bubble preview, live connection indicators, redacted log viewer, and formula-safe **CSV / Excel** exports. |

---

## System Architecture

The application follows a **layered, modular architecture** separating UI presentation, campaign orchestration, domain logic, pluggable senders, persistence, and cross-cutting security/logging.

### Component Flow Diagram

```mermaid
flowchart TD
    UI["Streamlit Dashboard\n(app.py + 9 pages)"]
    WH["Webhook Listener\n(webhook_server.py)"]

    subgraph Core["Core, Config & Security"]
        CFG["settings.py + pricing_defaults.json"]
        SEC["security.py\n(Fernet 0600 · Masking · Upload Validation)"]
        LOG["logging_setup.py\n(SensitiveDataFilter Redaction)"]
        MOD["models.py\n(Pydantic Domain Contracts)"]
    end

    subgraph Domain["Domain Services"]
        EXL["excel_processor.py (OpenPyXL)"]
        VAL["validator.py (phonenumbers E.164)"]
        OPT["opt_out.py (Global Suppression)"]
        TPL["templates.py (Local & Meta Sync)"]
        PER["personalization.py ({placeholder} / INR / Dates)"]
        LNK["links.py (Group & Channel Validator)"]
        CST["cost_estimator.py (India INR Engine)"]
    end

    subgraph Orch["Campaign Orchestration"]
        MGR["manager.py\n(Consent · Idempotency · State Machine)"]
        REP["reporter.py\n(Formula-Safe CSV / XLSX)"]
    end

    subgraph Senders["Pluggable Sender Layer"]
        BASE["BaseSender (ABC Interface)"]
        PW["PlaywrightWhatsAppSender\n(Singleton _PlaywrightWorker Thread)"]
        META["MetaCloudAPISender\n(HTTPX · Graph API v27.0)"]
    end

    subgraph Persist["Persistence Layer"]
        REPO["database.py + models.py + repository.py"]
        SQL["SQLite (WAL + Foreign Keys)"]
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
    MGR --> REPO
    PW -.implements.-> BASE
    META -.implements.-> BASE
    WH --> REPO
    REPO --> SQL
    META --> CFG
    META --> SEC
    PW --> SEC
    Domain --> MOD
    UI --> LOG
```

### Campaign Execution & Reliability Flow

```mermaid
sequenceDiagram
    actor User
    participant UI as Streamlit Composer
    participant CM as CampaignManager
    participant DB as SQLite Repository
    participant Sender as BaseSender (Playwright / Meta)
    participant WH as Webhook Server

    User->>UI: Review Pre-Send Summary & tick Consent + Confirmation
    UI->>CM: execute_campaign(pre_send_confirmed=True, consent_confirmed=True)
    CM->>DB: Load live opt-out suppression list
    loop For each valid unique contact
        CM->>DB: Lookup SHA-256 idempotency_key(campaign_uid::e164)
        alt Existing record found (incl. sending / unverified)
            CM-->>CM: Skip (no duplicate send / no blind retry)
        else New eligible recipient
            CM->>DB: Persist status = "sending"
            CM->>Sender: send_message(SendRequest)
            Sender-->>CM: SendResult(status, evidence, provider_id)
            CM->>DB: Update record (sent / delivered / read / failed / unverified)
        end
    end
    opt Mode B — Official Meta Cloud API
        WH->>WH: Verify X-Hub-Signature-256 (HMAC-SHA256)
        WH->>DB: Non-regressive status advance (sent → delivered → read)
    end
```

### Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Language** | Python 3.12 | Core backend and UI runtime |
| **Frontend** | Streamlit + Custom CSS Tokens | Responsive Dark/Light SaaS dashboard |
| **Mode A (Default)** | Playwright (Chromium) + `threading`/`queue` | Persistent WhatsApp Web automation on dedicated worker thread |
| **Mode B (Optional)** | HTTPX + Meta Cloud API (`v27.0`) | Official API integration & webhook delivery tracking |
| **Webhooks** | Python `http.server` + `hmac`/`hashlib` | Standalone `X-Hub-Signature-256` verified status listener |
| **Excel / Data** | OpenPyXL + Pandas | String-preserving `.xlsx` reader, tables, CSV/XLSX exports |
| **Validation** | Pydantic v2 + `phonenumbers` | Typed domain models & E.164 international phone validation |
| **Database** | SQLite + SQLAlchemy 2.x | Relational ORM with WAL mode, foreign keys & auto-rollback |
| **Security** | `cryptography` (Fernet) + `logging` | Encrypted local credentials (`0600`) & redacted rotating logs |
| **Config & Tests** | `python-dotenv` + `pytest` / `pytest-mock` | Environment configuration & 32 offline unit tests |

### Project Structure

```text
WA Automation/
├── app.py                           # Streamlit entrypoint (services, sidebar, theme, page router)
├── webhook_server.py                # Standalone Meta webhook HTTP listener
├── requirements.txt                 # Pinned compatible Python 3.12 dependencies
├── pytest.ini                       # Pytest configuration
├── .env.example                     # Environment configuration template
├── .gitignore                       # Excludes .env, DBs, sessions, encrypted creds & logs
├── .streamlit/config.toml           # Native dark theme defaults
├── src/
│   ├── config/
│   │   ├── settings.py              # Pydantic Settings + encrypted credential merger
│   │   └── pricing_defaults.json    # Verified India INR Meta rate card (2026-10-01)
│   ├── core/
│   │   ├── exceptions.py            # Typed exceptions (incl. uncertain_outcome)
│   │   ├── logging_setup.py         # Rotating logs + SensitiveDataFilter redaction
│   │   ├── models.py                # Pydantic domain models & MessageStatus enum
│   │   └── security.py              # Fernet store, masking, upload & formula guards
│   ├── db/
│   │   ├── schema.sql               # Reference SQLite DDL schema
│   │   ├── database.py              # SQLAlchemy engine, WAL mode, session_scope
│   │   ├── models.py                # ORM table models
│   │   └── repository.py            # CRUD, non-regressive webhooks, dashboard metrics
│   ├── contacts/
│   │   ├── excel_processor.py       # String-safe OpenPyXL reader & dynamic headers
│   │   ├── validator.py             # E.164 validation, duplicates & empty warnings
│   │   └── opt_out.py               # Global suppression enforcement
│   ├── messaging/
│   │   ├── templates.py             # Local CRUD & Meta approved template sync
│   │   ├── personalization.py       # Placeholders, defaults, INR & date formatting
│   │   ├── links.py                 # WhatsApp group & channel URL validator
│   │   └── cost_estimator.py        # India INR calculator & 100/1k/10k matrix
│   ├── senders/
│   │   ├── base.py                  # Abstract BaseSender contract
│   │   ├── playwright_sender.py     # Singleton worker thread + indicator verification
│   │   ├── meta_client.py           # Official Meta Graph API HTTPX client
│   │   └── webhook.py               # Challenge handshake & HMAC-SHA256 ingestion
│   ├── campaigns/
│   │   ├── manager.py               # Pre-send summary, consent gates, idempotency
│   │   └── reporter.py              # Formula-safe CSV & Excel report exporters
│   └── dashboard/
│       ├── styles.py                # Centralized Dark/Light CSS token system
│       ├── components.py            # Reusable KPI, preview, stepper & banner components
│       └── pages/                   # 9 modular Streamlit pages
├── scripts/generate_sample_excel.py # Generates sample_data/sample_contacts.xlsx
├── sample_data/sample_contacts.xlsx # Dummy test dataset with 5 extra dynamic columns
└── tests/                           # 32 offline automated unit tests
```

---

## Engineering Highlights (Real Problems Solved)

1. **Solved Playwright `Playwright connection closed` across Streamlit reruns**
   - *Problem:* Playwright's synchronous API is thread-affine (greenlet-bound), while Streamlit runs each page switch or button click on a different worker thread. Calling `_page` across reruns broke the browser connection.
   - *Fix:* Implemented a process-wide singleton `_PlaywrightWorker` thread backed by `queue.Queue` and `concurrent.futures.Future` in [`playwright_sender.py`](src/senders/playwright_sender.py). Every browser action executes on one consistent owner thread — Chromium stays alive across page navigation and `Refresh Status` checks.

2. **Solved false `Unverified` statuses in WhatsApp Web verification**
   - *Problem:* Unrelated CSS selectors shared a single `max()` baseline count, and WhatsApp Web's `inner_text()` injected zero-width characters (`\u200b`, `\xa0`), causing sent messages to fail snippet matching or look stuck in the composer.
   - *Fix:* Switched to per-selector baseline counts, outgoing `data-id` diff tracking, zero-width-safe text normalization, expanded modern `data-icon`/`aria-label` indicator checks (`msg-check`, `msg-dblcheck`, `msg-dblcheck-ack`), and a 12-second poll — while still refusing to falsely mark a message as `Delivered` without a real check indicator.

3. **Prevented CommonMark raw HTML rendering glitches in Streamlit**
   - *Fix:* Centralized HTML rendering in `_render_html()` and `_escape_with_br()` inside [`components.py`](src/dashboard/components.py), eliminating blank-line / indented code-block escapes across KPI cards and multi-paragraph WhatsApp previews.

---

## India Messaging Cost Snapshot (Mode B)

Based on Meta's per-delivered-message INR rate card (`+91`, effective **October 1, 2026**; source: [Meta Pricing Docs](https://developers.facebook.com/docs/whatsapp/pricing)):

| Recipients (Delivered) | Marketing (Excl. GST) | Marketing (+18% GST) | Utility (Excl. GST) | Utility (+18% GST) |
|---:|---:|---:|---:|---:|
| **100** | ₹86.31 | **₹101.85** | ₹11.50 | **₹13.57** |
| **1,000** | ₹863.10 | **₹1,018.46** | ₹115.00 | **₹135.70** |
| **10,000** | ₹8,631.00 | **₹10,184.58** | ₹1,150.00 | **₹1,357.00** |

*Unit rates: Marketing **₹0.8631/msg**, Utility/Authentication **₹0.1150/msg**. Inbound user replies are free; the first 1,000 Service replies/month/number are free. Playwright mode carries **₹0** Meta charges, though infrastructure, maintenance, and account-restriction risks apply. See [META_API_RESEARCH.md](META_API_RESEARCH.md) for full details and assumptions.*

---

## Quick Start — macOS Apple Silicon (M1–M4)

### 1. Clone & Create Virtual Environment
```bash
git clone https://github.com/neuralworklab-arch/WA-Automation.git
cd WA-Automation
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

> **Using `uv`:** `uv venv --python 3.12 .venv && source .venv/bin/activate && uv pip install -r requirements.txt`

### 2. Install Playwright Chromium Binary
```bash
playwright install chromium
```
On Apple Silicon Macs, Playwright installs the native `arm64` Chromium build automatically.

### 3. Configure Environment & Generate Sample Data
```bash
cp .env.example .env
python scripts/generate_sample_excel.py
```
*(Mode A works immediately with blank `META_*` variables.)*

### 4. Run Automated Tests
```bash
pytest
```
All 32 unit tests run offline and **never send real WhatsApp messages**.

### 5. Launch the Dashboard
```bash
streamlit run app.py
```
Open `http://localhost:8501` in your browser.

### 6. *(Optional)* Start the Meta Webhook Listener
```bash
source .venv/bin/activate
python webhook_server.py
```
Expose port `8080` via an HTTPS tunnel (e.g., Cloudflare Tunnel or ngrok) and register `https://<tunnel-domain>/webhook` in your Meta App Dashboard.

---

## Meta Cloud API Setup (Mode B)

1. Create a **Business** app on [Meta for Developers](https://developers.facebook.com/) and add the **WhatsApp** product.
2. Link a **WhatsApp Business Account (WABA)** inside your Meta Business Portfolio.
3. For production sending, complete **Meta Business Verification** and generate a permanent **System User Access Token** (`whatsapp_business_messaging`, `whatsapp_business_management`).
4. Copy **Access Token**, **Phone Number ID**, **WABA ID**, and **Graph API Version** (`v27.0`) from **WhatsApp → API Setup**.
5. For webhook verification, configure **Webhook Verify Token** and **Meta App Secret** (**App Settings → Basic**).
6. Enter credentials in `.env` or **Dashboard → WhatsApp Connection → Mode B** (stored encrypted in `data/credentials.enc`, `chmod 0600`).
7. Click **Validate Meta Connection** and **Sync Approved Templates**. Sending remains locked until validation succeeds.

---

## Security & Privacy Controls

- **Encrypted local credentials:** Meta tokens persist in `data/credentials.enc` (Fernet AES-128-CBC + HMAC-SHA256) with `data/.secret.key`, both `chmod 0600`.
- **Log & UI redaction:** `SensitiveDataFilter` strips Bearer headers, Meta `EAA...` tokens, secret assignments, and masks phone numbers before writing rotating logs.
- **Webhook authenticity:** Incoming POST requests without a valid constant-time `X-Hub-Signature-256` HMAC signature are rejected (`403`).
- **Upload & export hardening:** `.xlsx` uploads check extension, 10 MB limit, and OOXML ZIP magic bytes (`PK\x03\x04`). CSV/Excel exports neutralize formula-injection prefixes (`=`, `+`, `-`, `@`).
- **Git hygiene:** `.env`, `data/*.db`, `data/credentials.enc`, `data/.secret.key`, `sessions/`, and logs are excluded via [`.gitignore`](.gitignore).
- **Safe startup:** Never sends messages automatically or switches sending modes without user confirmation.

---

## Testing & Verification Scope

```text
32 passed — offline pytest suite covering:
  • Excel string-preservation & dynamic column validation
  • International phone validation & opt-out suppression
  • Personalization, INR/date formatting, defaults & link checks
  • India INR cost estimator & 100 / 1,000 / 10,000 comparison matrix
  • SQLite/SQLAlchemy CRUD & non-regressive webhook status updates
  • Meta API HTTPX mock client (validation gate, rate limits, timeouts)
  • Webhook challenge & HMAC-SHA256 signature verification
  • Playwright singleton worker thread affinity & indicator parsing
  • Campaign consent gates, idempotency & formula-safe exports
  • Secret/phone masking, log redaction & Fernet credential encryption
```

**Requires manual live verification with real accounts & consenting recipients:**
1. Live **Meta Cloud API** validation, template sync, and webhook delivery over HTTPS.
2. Live **Playwright WhatsApp Web** QR authentication and selector verification against the latest WhatsApp Web client.

---

## Documentation Index

| Document | Description |
|---|---|
| [architecture.md](architecture.md) | Extended architecture reference, module table & database notes |
| [META_API_RESEARCH.md](META_API_RESEARCH.md) | Official Meta setup, limits, pacing, templates & India INR pricing research |
| [ALTERNATIVE_APPROACHES.md](ALTERNATIVE_APPROACHES.md) | Comparison of BSPs, Business App, Click-to-Chat, Playwright, `whatsapp-web.js`, SMS & Email |
| [src/db/schema.sql](src/db/schema.sql) | Standalone relational SQLite DDL schema |
| [INTERVIEW_DEMO_GUIDE.md](INTERVIEW_DEMO_GUIDE.md) | 8–10 minute technical interview walkthrough & Q&A notes |
| [REQUIREMENTS_TRACEABILITY.md](REQUIREMENTS_TRACEABILITY.md) | Requirement-to-module & test traceability matrix |
| [.env.example](.env.example) | Environment variables reference |

---

<div align="center">

*Built for reliability, transparency, and compliance-first WhatsApp automation.*

</div>
