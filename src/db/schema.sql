-- =============================================================================
-- WhatsApp Message Automation System (Dual Mode) — SQLite Schema
-- Managed at runtime by SQLAlchemy 2.x (src/db/models.py).
-- This standalone file documents the exact relational schema for reference.
-- =============================================================================

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    whatsapp_number_raw TEXT NOT NULL,
    whatsapp_number_e164 TEXT NOT NULL UNIQUE,
    country_code TEXT,
    opt_in_status BOOLEAN NOT NULL DEFAULT 0,
    opt_in_source TEXT,
    opt_in_timestamp DATETIME,
    customer_service_window_expires_at DATETIME,
    extra_fields_json TEXT NOT NULL DEFAULT '{}',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_contacts_e164 ON contacts (whatsapp_number_e164);

CREATE TABLE IF NOT EXISTS opt_outs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    whatsapp_number_e164 TEXT NOT NULL UNIQUE,
    reason TEXT,
    source TEXT NOT NULL DEFAULT 'manual',
    opted_out_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_opt_outs_e164 ON opt_outs (whatsapp_number_e164);

CREATE TABLE IF NOT EXISTS message_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    body TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'utility',
    source TEXT NOT NULL DEFAULT 'local',
    meta_template_name TEXT,
    meta_language TEXT,
    meta_status TEXT,
    meta_components_json TEXT,
    default_values_json TEXT NOT NULL DEFAULT '{}',
    link_url TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_uid TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    sending_mode TEXT NOT NULL,
    template_name TEXT,
    message_category TEXT,
    link_url TEXT,
    total_uploaded INTEGER NOT NULL DEFAULT 0,
    valid_count INTEGER NOT NULL DEFAULT 0,
    invalid_count INTEGER NOT NULL DEFAULT 0,
    duplicate_count INTEGER NOT NULL DEFAULT 0,
    opted_out_count INTEGER NOT NULL DEFAULT 0,
    eligible_count INTEGER NOT NULL DEFAULT 0,
    estimated_cost_inr REAL NOT NULL DEFAULT 0.0,
    consent_confirmed BOOLEAN NOT NULL DEFAULT 0,
    pre_send_confirmed BOOLEAN NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at DATETIME
);

CREATE TABLE IF NOT EXISTS message_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL,
    campaign_uid TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    recipient_name TEXT NOT NULL,
    recipient_number_e164 TEXT NOT NULL,
    personalized_message TEXT NOT NULL,
    sending_mode TEXT NOT NULL,
    message_category TEXT,
    status TEXT NOT NULL,
    status_evidence TEXT,
    failure_reason TEXT,
    provider_message_id TEXT,
    estimated_unit_cost_inr REAL DEFAULT 0.0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (campaign_id) REFERENCES campaigns (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_message_records_campaign_uid ON message_records (campaign_uid);
CREATE INDEX IF NOT EXISTS ix_message_records_provider_id ON message_records (provider_message_id);
CREATE INDEX IF NOT EXISTS ix_message_records_status ON message_records (status);

CREATE TABLE IF NOT EXISTS webhook_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider_message_id TEXT,
    event_status TEXT NOT NULL,
    recipient_number_e164 TEXT,
    raw_payload_json TEXT NOT NULL,
    signature_verified BOOLEAN NOT NULL DEFAULT 0,
    error_code TEXT,
    error_title TEXT,
    received_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_webhook_events_provider_id ON webhook_events (provider_message_id);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
