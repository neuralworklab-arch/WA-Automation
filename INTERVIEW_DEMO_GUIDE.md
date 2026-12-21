# Interview Demonstration Guide

Use this 8–10 minute walkthrough to present the **Dual-Mode WhatsApp Message Automation System** cleanly during a technical interview.

## Pre-Demo Prep
1. Activate `.venv` and run `pytest` once beforehand to confirm all offline tests pass.
2. Run `python scripts/generate_sample_excel.py` so `sample_data/sample_contacts.xlsx` is ready.
3. Launch the dashboard: `streamlit run app.py`.
4. Never expose real tokens or private customer phone numbers on screen.

## Walkthrough Sequence

### 1. Architecture & Engineering Discipline (1–2 min)
- Open `architecture.md` and walk through the layered modular structure (`core`, `config`, `db`, `contacts`, `messaging`, `senders`, `campaigns`, `dashboard`).
- Highlight the **`BaseSender`** abstraction (`src/senders/base.py`): both `MetaCloudAPISender` and `PlaywrightWhatsAppSender` implement the exact same contract.
- Call out the strict engineering guardrails: zero Selenium, zero mock demo mode, zero fabricated delivery stats, no automatic mode switching, no blind retries on uncertain outcomes.

### 2. Dual Sending Modes & Security (`WhatsApp Connection`, 1.5 min)
- Show Mode A (Meta Cloud API): sending is **disabled until validated**, credentials encrypt locally (`data/credentials.enc`, `chmod 0600`), tokens are masked in UI and redacted in logs (`SensitiveDataFilter`).
- Show Mode B (Playwright WhatsApp Web): works independently without Meta credentials, displays a clear unofficial-automation warning, provides QR login, cancellation, and secure logout/session deletion.

### 3. Excel Upload & Data Hygiene (`Contacts`, 1.5 min)
- Upload `sample_data/sample_contacts.xlsx`.
- Show dynamic column detection (`amount`, `due_date`, `city`, `customer_id`, `product_name`, `opt_in`), string-preserved phone numbers, E.164 normalization via `phonenumbers`, invalid row report, duplicate detection, and empty-value warnings.

### 4. Personalization, Link Validation & Meta Mapping (`Message Composer`, 1.5 min)
- Demonstrate `{name}`, `{amount}` (Indian grouping), and `{due_date}` formatting.
- Show unknown placeholder detection by typing `{nonexistent}` and watching the warning fire.
- Paste `https://chat.whatsapp.com/AbCdEfGhIjKlMnOp` to show format validation **explicitly distinguished** from verifying that the invite is active.
- Point out the Pre-Send Confirmation Summary requiring **both** consent verification and explicit confirmation before sending.

### 5. Cost Estimation Engine (`Cost Calculator`, 1 min)
- Show the **100 / 1,000 / 10,000** Marketing vs Utility India INR matrix (with source URL, effective date `2026-10-01`, and 18% GST).
- Switch to Playwright mode to show ₹0 Meta API charge while transparently listing real infrastructure, maintenance, and account-risk costs.

### 6. Reliability, Webhook Integrity & Reports (`Campaign History`, `Opt-Out Management`, `Settings`, 1.5 min)
- Explain the SHA-256 `(campaign_uid, recipient_e164)` idempotency key preventing duplicate sends and blind retries on uncertain timeouts.
- Show `src/senders/webhook.py`: constant-time `X-Hub-Signature-256` HMAC verification and non-regressive status progression (`submitted → sent → delivered → read`).
- Show redacted logs in **Settings**, opt-out suppression enforcement in **Opt-Out Management**, and formula-safe CSV/XLSX exports in **Campaign History**.

## Likely Technical Interview Questions & Key Points
- **Why not retry failed HTTP POST timeouts?** A timeout may occur *after* Meta accepted the message; retrying blindly risks double-charging and spamming customers. Mark as `unverified` and reconcile via webhook/logs.
- **Why read Excel with `openpyxl` instead of raw `pandas.read_excel`?** Default pandas/Excel type inference turns phone numbers into floats (`9.19876E+11` or trailing `.0`) and strips leading `+`/`0`. Reading cell values directly preserves them as exact strings.
- **How do you prevent secrets leaking into logs?** `SensitiveDataFilter` redacts `Bearer` headers, Meta `EAA...` tokens, key/value token assignments, and full E.164 numbers before writing to rotating logs.
- **Why didn't you add Selenium or stealth/anti-detection plugins?** Requirement strictly prohibits Selenium and anti-detection/ban-bypass features. Playwright provides clean persistent contexts with explicit compliance warnings, while Meta Cloud API is the recommended compliant production path.
