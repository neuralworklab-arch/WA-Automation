"""SQLAlchemy 2.x ORM models matching src/db/schema.sql."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class ContactORM(Base):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    whatsapp_number_raw: Mapped[str] = mapped_column(String(64), nullable=False)
    whatsapp_number_e164: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True, index=True
    )
    country_code: Mapped[str | None] = mapped_column(String(16), nullable=True)
    opt_in_status: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    opt_in_source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    opt_in_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    customer_service_window_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    extra_fields_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class OptOutORM(Base):
    __tablename__ = "opt_outs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    whatsapp_number_e164: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True, index=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="manual")
    opted_out_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MessageTemplateORM(Base):
    __tablename__ = "message_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="utility")
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="local")
    meta_template_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    meta_language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    meta_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    meta_components_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_values_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    link_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class CampaignORM(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_uid: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    sending_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    template_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    message_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    link_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_uploaded: Mapped[int] = mapped_column(Integer, default=0)
    valid_count: Mapped[int] = mapped_column(Integer, default=0)
    invalid_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0)
    opted_out_count: Mapped[int] = mapped_column(Integer, default=0)
    eligible_count: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_inr: Mapped[float] = mapped_column(Float, default=0.0)
    consent_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    pre_send_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    messages: Mapped[list["MessageRecordORM"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )


class MessageRecordORM(Base):
    __tablename__ = "message_records"
    __table_args__ = (
        Index("ix_message_records_campaign_uid", "campaign_uid"),
        Index("ix_message_records_provider_id", "provider_message_id"),
        Index("ix_message_records_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False
    )
    campaign_uid: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    recipient_name: Mapped[str] = mapped_column(String(255), nullable=False)
    recipient_number_e164: Mapped[str] = mapped_column(String(32), nullable=False)
    personalized_message: Mapped[str] = mapped_column(Text, nullable=False)
    sending_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    message_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    status_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    estimated_unit_cost_inr: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    campaign: Mapped[CampaignORM] = relationship(back_populates="messages")


class WebhookEventORM(Base):
    __tablename__ = "webhook_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_message_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, index=True
    )
    event_status: Mapped[str] = mapped_column(String(64), nullable=False)
    recipient_number_e164: Mapped[str | None] = mapped_column(String(32), nullable=True)
    raw_payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    signature_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AppSettingORM(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
