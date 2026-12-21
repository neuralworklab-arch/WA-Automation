"""Pydantic domain models shared across all modules."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class SendingMode(str, Enum):
    META_API = "meta_api"
    PLAYWRIGHT_WEB = "playwright_web"


class MessageCategory(str, Enum):
    MARKETING = "marketing"
    UTILITY = "utility"
    AUTHENTICATION = "authentication"
    SERVICE = "service"


class MessageStatus(str, Enum):
    SENDING = "sending"
    SUBMITTED = "submitted"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"
    SKIPPED = "skipped"
    UNVERIFIED = "unverified"


class ContactRecord(BaseModel):
    name: str
    whatsapp_number_raw: str
    whatsapp_number_e164: str | None = None
    country_code: str | None = None
    opt_in_status: bool = False
    opt_in_source: str | None = None
    customer_service_window_expires_at: datetime | None = None
    extra_fields: dict[str, Any] = Field(default_factory=dict)
    is_valid: bool = True
    is_duplicate: bool = False
    is_opted_out: bool = False
    issues: list[str] = Field(default_factory=list)


class ExcelValidationReport(BaseModel):
    filename: str
    headers: list[str]
    extra_columns: list[str]
    total_rows: int
    valid_contacts: list[ContactRecord]
    invalid_contacts: list[ContactRecord]
    duplicate_contacts: list[ContactRecord]
    opted_out_contacts: list[ContactRecord]
    empty_value_warnings: list[dict[str, Any]] = Field(default_factory=list)

    @property
    def eligible_count(self) -> int:
        return sum(
            1
            for c in self.valid_contacts
            if not c.is_duplicate and not c.is_opted_out and c.opt_in_status
        )


class LinkValidationResult(BaseModel):
    url: str
    is_valid_format: bool
    link_type: str | None = None  # "group", "channel", or None
    reason: str
    active_status_note: str = (
        "URL format validation does NOT confirm that the invite link is currently active or unrestricted."
    )


class PersonalizationResult(BaseModel):
    rendered_text: str
    placeholders_found: list[str] = Field(default_factory=list)
    unknown_placeholders: list[str] = Field(default_factory=list)
    missing_values: list[str] = Field(default_factory=list)
    defaults_applied: dict[str, str] = Field(default_factory=dict)
    skipped: bool = False
    skip_reason: str | None = None


class PricingConfig(BaseModel):
    country: str = "IN"
    country_name: str = "India (+91)"
    currency: str = "INR"
    currency_symbol: str = "₹"
    effective_date: str
    verified_date: str
    billing_model: str = "per_delivered_message"
    source_url: str
    notes: str = ""
    marketing_rate: float = Field(ge=0.0)
    utility_rate: float = Field(ge=0.0)
    authentication_rate: float = Field(default=0.115, ge=0.0)
    service_rate: float = Field(default=0.115, ge=0.0)
    free_service_messages_per_month: int = Field(default=1000, ge=0)
    gst_rate: float = Field(default=0.18, ge=0.0, le=1.0)
    bsp_markup_per_message: float = Field(default=0.0, ge=0.0)
    bsp_monthly_platform_fee: float = Field(default=0.0, ge=0.0)
    utility_volume_tiers: list[dict[str, Any]] = Field(default_factory=list)


class CostEstimate(BaseModel):
    mode: SendingMode
    category: MessageCategory | None = None
    recipient_count: int
    billable_count: int
    free_allowance_applied: int = 0
    unit_meta_rate_inr: float = 0.0
    unit_bsp_markup_inr: float = 0.0
    meta_subtotal_inr: float = 0.0
    bsp_markup_total_inr: float = 0.0
    bsp_platform_fee_inr: float = 0.0
    taxable_subtotal_inr: float = 0.0
    gst_rate: float = 0.0
    gst_amount_inr: float = 0.0
    total_estimated_inr: float = 0.0
    pricing_source_url: str = ""
    effective_date: str = ""
    notes: str = ""


class PreSendSummary(BaseModel):
    sending_mode: SendingMode
    total_uploaded: int
    valid_count: int
    invalid_count: int
    duplicate_count: int
    opted_out_count: int
    missing_opt_in_count: int
    eligible_count: int
    sample_messages: list[dict[str, str]]
    link_url: str | None = None
    link_type: str | None = None
    estimated_cost: CostEstimate
    consent_verified: bool
    warnings: list[str] = Field(default_factory=list)


class ConnectionStatus(BaseModel):
    mode: SendingMode
    connected: bool
    label: str
    details: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class MetaTemplate(BaseModel):
    name: str
    language: str
    status: str
    category: str
    components: list[dict[str, Any]] = Field(default_factory=list)
    body_text: str = ""
    body_variable_count: int = 0
    header_variable_count: int = 0
    has_url_button: bool = False
    url_button_dynamic: bool = False


class SendRequest(BaseModel):
    campaign_uid: str
    recipient_name: str
    recipient_number_e164: str
    message_text: str
    category: MessageCategory | None = None
    opt_in_verified: bool = False
    customer_service_window_open: bool = False
    # Meta template fields
    meta_template_name: str | None = None
    meta_language: str = "en"
    meta_body_parameters: list[str] = Field(default_factory=list)
    meta_header_parameters: list[str] = Field(default_factory=list)
    meta_button_url_param: str | None = None


class SendResult(BaseModel):
    status: MessageStatus
    provider_message_id: str | None = None
    evidence: str
    failure_reason: str | None = None
    uncertain_outcome: bool = False
    error_code: str | None = None
    raw_response_summary: dict[str, Any] = Field(default_factory=dict)
