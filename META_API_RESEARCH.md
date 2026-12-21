# Assignment Task 1 — Official Meta WhatsApp Cloud API Research

> **Research Verification Date:** December 20, 2026  
> **Primary Official Reference Hub:** https://developers.facebook.com/docs/whatsapp/

All pricing figures, limits, and rules below are grounded in official Meta documentation and published India INR rate-card updates. Always verify live rates inside **Meta Business Manager → Billing & Payments** and the official rate card before committing production spend.

---

## 1. Meta Business Platform Setup

To send messages via the official **WhatsApp Cloud API** (Mode A):

1. **Create a Meta Business Portfolio (formerly Business Manager):** Register your organization at https://business.facebook.com/ with accurate legal name, address, website, and business email.
2. **Create a Meta Developer App:** In https://developers.facebook.com/, create an app of type **Business** and add the **WhatsApp** product.
3. **Create / Link a WhatsApp Business Account (WABA):** Attach a WABA to your Business Portfolio and add a business phone number (must be capable of receiving SMS or voice verification OTP and must not currently be active on the standard consumer/business app unless migrated properly).
4. **Configure Payment Method:** Attach a valid billing method (INR card/net banking/invoicing for Indian accounts) in Business Portfolio billing settings. Accounts without a verified payment method risk having outgoing billable messages blocked.
5. **Set Up Webhooks:** Configure an HTTPS callback URL and verify token to receive real-time delivery receipts (`sent`, `delivered`, `read`, `failed`) and inbound user replies.

**Official Docs:**
- Get Started: https://developers.facebook.com/docs/whatsapp/cloud-api/get-started
- Overview: https://developers.facebook.com/docs/whatsapp/cloud-api/overview

---

## 2. Business Verification Requirements

Business Verification proves your organization is a legitimate legal entity. It is **not required just to test with sandbox/test numbers**, but it is key for scaling messaging limits, official brand trust, and production operations.

- **Documents typically required (India):** GST Certificate, Certificate of Incorporation, PAN / Business Registration, Utility Bill, or Bank Statement matching the legal business name and address/phone number.
- **Verification methods:** Domain verification, business email confirmation, phone/SMS OTP, or official document upload inside **Security Center → Business Verification**.
- **Outcome:** Completing verification unlocks higher messaging tiers (starting at 2,000+ unique users/24h under current portfolio scaling paths) and eligibility for Official Business Account (blue check) review.

**Official Docs:** https://www.facebook.com/business/help/2058515294227817

---

## 3. Access Token, Phone Number ID & WABA Configuration

| Parameter | Purpose | Where Found |
|---|---|---|
| **Access Token** | Bearer token authenticating Graph API calls (`Authorization: Bearer <token>`). Use a **permanent System User Token** for production — never rely on the 24-hour temporary token from API Setup. | Business Settings → Users → System Users (permissions: `whatsapp_business_messaging`, `whatsapp_business_management`) |
| **Phone Number ID** | Identifies the specific sender phone number used in `POST /{version}/{phone_number_id}/messages`. | App Dashboard → WhatsApp → API Setup |
| **WABA ID** | Identifies the WhatsApp Business Account used for fetching approved templates (`GET /{version}/{waba_id}/message_templates`). | App Dashboard → WhatsApp → API Setup |
| **Graph API Version** | API schema version prefix. As of late 2026, the latest stable Graph API version is **`v27.0`**. | https://developers.facebook.com/docs/whatsapp/changelog |
| **App Secret** | Used to validate `X-Hub-Signature-256` HMAC-SHA256 signatures on incoming webhook POST requests. | App Dashboard → App Settings → Basic |

**Security best practice:** Store tokens in environment variables or an encrypted local store (`chmod 0600`), never commit them to Git, and redact them from logs and UI output.

---

## 4. Message Template Approval

Business-initiated messages sent **outside an open 24-hour customer service window** must use a **pre-approved message template**.

- **Categories:**
  - **Marketing:** Promotions, offers, product announcements, re-engagement, community invites.
  - **Utility:** Transactional updates directly tied to an existing customer relationship (order updates, payment reminders, receipts, appointment alerts).
  - **Authentication:** One-Time Passcodes (OTPs) and verification codes.
- **Approval rules:**
  - Variables must use sequential positional syntax: `{{1}}`, `{{2}}`, `{{3}}` — no skipped numbers.
  - Templates cannot contain misleading claims, prohibited goods, or uncategorized promotional text disguised as Utility (Meta may automatically reclassify templates).
  - Templates are monitored post-approval for quality rating; high user block/report rates cause templates to be **paused** or **disabled**.

**Official Docs:** https://developers.facebook.com/docs/whatsapp/message-templates/guidelines

---

## 5. The 24-Hour Customer Service Window

- When a WhatsApp user **sends a message to your business**, a **24-hour customer service window** opens (and resets on each new inbound user message).
- **Inside the window:** You may send free-form **service messages** (text, media, interactive buttons) without a pre-approved template.
- **Outside the window:** You **must** send a Meta-approved **message template** (`marketing`, `utility`, or `authentication`). Free-form text requests fail with API error `131047` (*Re-engagement message*).
- **Free Entry Point (FEP) Window:** When a user initiates a chat via a **Click-to-WhatsApp Ad** (Facebook/Instagram) or Facebook Page CTA button, a Free Entry Point window (up to **7 days / 168 hours**) applies during which messages exchanged are free of Meta per-message charges.

**Official Docs:** https://developers.facebook.com/docs/whatsapp/conversation-types

---

## 6. Recipient Opt-In Requirements

Meta's **WhatsApp Business Messaging Policy** mandates explicit prior opt-in before sending business-initiated messages:

- Consent must clearly state: (1) **business name**, (2) **explicit intent** to receive messages on WhatsApp, and (3) what **types of messages** will be sent (e.g., payment reminders, order alerts, or promotional offers).
- Valid collection channels: web checkout checkbox (unchecked by default), SMS/email opt-in, inbound WhatsApp keyword (`START`), paper form, or IVR confirmation.
- Businesses must maintain an auditable **opt-in source/timestamp** and honor **opt-out requests** (`STOP`, unsubscribe link, or direct request) immediately.

**Official Docs:** https://developers.facebook.com/docs/whatsapp/overview/getting-opt-in

---

## 7. Excel-to-Template Variable Mapping

Meta Cloud API templates use ordered positional placeholders (`{{1}}`, `{{2}}`, `{{3}}`), whereas Excel sheets use descriptive column names (`name`, `amount`, `due_date`).

Example approved Utility template:
> `Hello {{1}}, your pending amount is Rs. {{2}}. Please complete your payment before {{3}}.`

Mapping performed by this application:
- `{{1}}` → `name` (e.g., `Aarav Sharma`)
- `{{2}}` → `amount` (formatted Indian grouping, e.g., `2,450`)
- `{{3}}` → `due_date` (formatted date, e.g., `28 Dec 2026`)

API `components` payload sent to Graph API:
```json
{
  "messaging_product": "whatsapp",
  "to": "919876543210",
  "type": "template",
  "template": {
    "name": "payment_reminder_utility",
    "language": { "code": "en" },
    "components": [
      {
        "type": "body",
        "parameters": [
          { "type": "text", "text": "Aarav Sharma" },
          { "type": "text", "text": "2,450" },
          { "type": "text", "text": "28 Dec 2026" }
        ]
      }
    ]
  }
}
```
Every row is validated for missing values before sending, preventing Meta API parameter-count rejection errors (`132000` / `132012`).

---

## 8. Group and Channel Link Support

- **Format:** Group invites (`https://chat.whatsapp.com/<code\>`) and Channel links (`https://whatsapp.com/channel/<id\>`).
- **Inside Meta API templates:**
  - **Body text:** Static links may be embedded if approved during template review, though links promoting group/community growth frequently trigger **Marketing** categorization and stricter spam scrutiny.
  - **CTA URL Buttons:** Templates allow at most **2 URL buttons** (max 25-character label; max **10 total buttons** grouped contiguously). Dynamic URL variables (`{{1}}`) are allowed **only at the end** of the URL path, and domains should comply with Meta template/domain policies.
  - **Groups API:** Programmatic group creation and invite link generation is handled separately via the **Groups API** (restricted to eligible Official Business Accounts).
- **Important distinction:** Syntax validation in software **cannot confirm** whether a group invite or channel link is currently active, expired, or revoked by WhatsApp.

**Official Docs:** https://developers.facebook.com/docs/whatsapp/cloud-api/groups

---

## 9. Current Messaging Limits & Portfolio Pacing (New Accounts)

Meta enforces messaging limits at the **Business Portfolio level** (shared across all phone numbers under that portfolio) based on **unique WhatsApp users messaged** via business-initiated templates in a **rolling 24-hour period**.

| Tier | Max Unique Users / 24 Hours | How Reached |
|---|---|---|
| **Tier 0 (Initial)** | **250** | Default for newly created Business Portfolios |
| **Tier 1** | **2,000** | Complete Business Verification **or** send 2,000 high-quality delivered messages over 30 days |
| **Tier 2** | **10,000** | Automatic scaling based on volume + High/Medium quality rating |
| **Tier 3** | **100,000** | Automatic scaling |
| **Unlimited** | **Unlimited** | Automatic scaling |

**Additional Safeguards:**
- **Business Portfolio Pacing:** New portfolios (<500,000 template messages over 365 days) or flagged accounts may have large campaigns throttled. Meta holds later messages with `message_status: "held_for_quality_assessment"` while measuring blocks/reports. Negative feedback drops remaining held messages (error `135000`).
- **Throughput (MPS):** Technical API speed is enforced separately from daily unique-user caps. Exceeding messages-per-second returns error **`130429`**.

**Official Docs:**
- Messaging Limits: https://developers.facebook.com/docs/whatsapp/messaging-limits
- Portfolio Pacing: https://developers.facebook.com/docs/whatsapp/message-templates/portfolio-pacing
- Throughput: https://developers.facebook.com/docs/whatsapp/cloud-api/overview#throughput

---

## 10. Compliant Scaling Beyond Initial Limits

To safely scale from 250 → 2,000 → 10,000+ recipients:
1. Complete **Meta Business Verification** and keep your Display Name compliant.
2. Maintain **High (Green) quality rating** by messaging only explicitly opted-in recipients and honoring opt-outs immediately.
3. Segment campaigns into smaller warm-up batches (e.g., most engaged customers first) to pass **Business Portfolio Pacing** checks cleanly.
4. Use **Utility** templates strictly for true transactional updates; never disguise promotional copy as Utility.
5. Monitor webhook feedback (`failed`, error `131048` / `130429` / `135000`) and implement exponential backoff strictly for retryable rate-limit errors — never blindly retry uncertain timeouts.
6. Provide clear, one-tap opt-out options inside templates (e.g., Quick Reply button `"Stop updates"`).

---

## 11. Marketing & Utility Messaging Costs for Indian Recipients (+91)

Meta bills on a **per-delivered-message** basis (shifted from legacy 24-hour conversation billing), localized to **Indian Rupees (INR)** for Indian billing accounts.

### Official Meta Rate Card — India (`+91`)
- **Effective Date:** October 1, 2026
- **Source URL:** https://developers.facebook.com/docs/whatsapp/pricing
- **Currency:** INR (`₹`) — **exclusive of 18% GST** and any optional BSP fees.

| Message Category | Meta Rate per Delivered Message (Excl. GST) | With 18% GST | Notes |
|---|---|---|---|
| **Marketing** | **₹0.8631** | ₹1.0185 | Promotions, offers, cart recovery, re-engagement |
| **Utility** | **₹0.1150** | ₹0.1357 | Payment reminders, order/shipping updates, receipts |
| **Authentication (Domestic)** | **₹0.1150** | ₹0.1357 | OTPs & login verification (international auth differs) |
| **Service (Free-form replies)** | **₹0.1150** after allowance | ₹0.1357 | First **1,000 service messages/month per phone number are free** |

*Inbound user messages are always **₹0.00**.*

### Cost Calculations: 100 / 1,000 / 10,000 Recipients (India, INR)

| Volume (Delivered) | Marketing Excl. GST | Marketing + 18% GST | Utility Excl. GST | Utility + 18% GST |
|---:|---:|---:|---:|---:|
| **100** | ₹86.31 | **₹101.85** | ₹11.50 | **₹13.57** |
| **1,000** | ₹863.10 | **₹1,018.46** | ₹115.00 | **₹135.70** |
| **10,000** | ₹8,631.00 | **₹10,184.58** | ₹1,150.00 | **₹1,357.00** |

### Assumptions & Disclosures
1. **100% delivery assumption:** Totals assume every recipient receives the message (`delivered` status). Meta charges only on successful delivery.
2. **Taxes:** **18% GST** is applied to Indian business billing accounts and shown explicitly above.
3. **Free allowances:** Outbound Marketing and Utility templates have **no monthly free quota**. The **1,000/month free allowance** applies strictly to non-template **Service** replies per business phone number. Free Entry Point (Click-to-WhatsApp Ad) windows waive charges for messages sent inside that active window.
4. **Volume Tiers:** Meta publishes discounted volume slabs for very high monthly Utility/Authentication volumes (typically millions of messages/month). For 100–10,000 recipients, the standard **₹0.1150** Utility rate applies.
5. **BSP / Partner Fees:** Direct Cloud API usage carries **₹0** BSP markup and **₹0** platform fee. If routed via a BSP (e.g., Wati, Gupshup, Interakt, AiSensy, Twilio), add the provider's monthly subscription and per-message markup (commonly 10%–26% on top of Meta base rates). Both are configurable inside the app's **Cost Calculator**.

---

## 12. Key Official Source URLs

- WhatsApp Business Platform Documentation: https://developers.facebook.com/docs/whatsapp/
- WhatsApp Pricing & Rate Cards: https://developers.facebook.com/docs/whatsapp/pricing
- Messaging Limits: https://developers.facebook.com/docs/whatsapp/messaging-limits
- Business Portfolio Pacing: https://developers.facebook.com/docs/whatsapp/message-templates/portfolio-pacing
- Message Template Guidelines: https://developers.facebook.com/docs/whatsapp/message-templates/guidelines
- Opt-In Guidelines: https://developers.facebook.com/docs/whatsapp/overview/getting-opt-in
- Cloud API Changelog: https://developers.facebook.com/docs/whatsapp/changelog
- Groups API: https://developers.facebook.com/docs/whatsapp/cloud-api/groups
