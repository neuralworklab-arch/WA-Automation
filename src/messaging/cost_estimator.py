"""Cost Estimation Engine for Meta Cloud API (India INR) and Playwright mode."""

from __future__ import annotations

from typing import Any

from src.core.models import CostEstimate, MessageCategory, PricingConfig, SendingMode


def _resolve_utility_unit_rate(config: PricingConfig, volume: int) -> float:
    """Select applicable utility rate using configured volume tiers (if any)."""
    if not config.utility_volume_tiers:
        return config.utility_rate
    matched = config.utility_rate
    for tier in config.utility_volume_tiers:
        min_v = int(tier.get("min_volume", 0))
        max_v = tier.get("max_volume")
        if volume >= min_v and (max_v is None or volume <= int(max_v)):
            matched = float(tier.get("unit_rate", config.utility_rate))
    return matched


def estimate_cost(
    *,
    mode: SendingMode,
    recipient_count: int,
    config: PricingConfig,
    category: MessageCategory = MessageCategory.UTILITY,
    include_gst: bool = True,
    include_monthly_platform_fee: bool = False,
    apply_service_free_allowance: bool = True,
    free_entry_point_count: int = 0,
    already_used_service_allowance: int = 0,
) -> CostEstimate:
    """Calculate estimated messaging cost for the selected mode and category."""
    count = max(0, int(recipient_count))
    fep = min(count, max(0, int(free_entry_point_count)))

    if mode == SendingMode.PLAYWRIGHT_WEB:
        return CostEstimate(
            mode=mode,
            category=None,
            recipient_count=count,
            billable_count=0,
            free_allowance_applied=0,
            unit_meta_rate_inr=0.0,
            unit_bsp_markup_inr=0.0,
            meta_subtotal_inr=0.0,
            bsp_markup_total_inr=0.0,
            bsp_platform_fee_inr=0.0,
            taxable_subtotal_inr=0.0,
            gst_rate=0.0,
            gst_amount_inr=0.0,
            total_estimated_inr=0.0,
            pricing_source_url="N/A (Playwright WhatsApp Web Mode)",
            effective_date=config.effective_date,
            notes=(
                "Zero Meta API messaging charges apply in Playwright WhatsApp Web mode. "
                "However, internet connectivity, local machine/cloud infrastructure, "
                "maintenance effort, and unofficial-automation account risk still apply."
            ),
        )

    # Meta Cloud API pricing
    if category == MessageCategory.MARKETING:
        unit_rate = config.marketing_rate
    elif category == MessageCategory.UTILITY:
        unit_rate = _resolve_utility_unit_rate(config, count)
    elif category == MessageCategory.AUTHENTICATION:
        unit_rate = config.authentication_rate
    else:
        unit_rate = config.service_rate

    free_allowance = fep
    remaining = count - fep

    if category == MessageCategory.SERVICE and apply_service_free_allowance:
        avail_free = max(0, config.free_service_messages_per_month - already_used_service_allowance)
        applied_service_free = min(remaining, avail_free)
        free_allowance += applied_service_free
        remaining -= applied_service_free

    billable = max(0, remaining)
    meta_subtotal = round(billable * unit_rate, 4)
    bsp_markup_total = round(billable * config.bsp_markup_per_message, 4)
    platform_fee = round(config.bsp_monthly_platform_fee if include_monthly_platform_fee else 0.0, 4)
    taxable_subtotal = round(meta_subtotal + bsp_markup_total + platform_fee, 4)
    gst_rate = config.gst_rate if include_gst else 0.0
    gst_amount = round(taxable_subtotal * gst_rate, 4)
    total = round(taxable_subtotal + gst_amount, 2)

    return CostEstimate(
        mode=mode,
        category=category,
        recipient_count=count,
        billable_count=billable,
        free_allowance_applied=free_allowance,
        unit_meta_rate_inr=unit_rate,
        unit_bsp_markup_inr=config.bsp_markup_per_message,
        meta_subtotal_inr=round(meta_subtotal, 2),
        bsp_markup_total_inr=round(bsp_markup_total, 2),
        bsp_platform_fee_inr=round(platform_fee, 2),
        taxable_subtotal_inr=round(taxable_subtotal, 2),
        gst_rate=gst_rate,
        gst_amount_inr=round(gst_amount, 2),
        total_estimated_inr=total,
        pricing_source_url=config.source_url,
        effective_date=config.effective_date,
        notes=config.notes,
    )


def build_comparison_table(
    config: PricingConfig,
    volumes: tuple[int, ...] = (100, 1000, 10000),
    include_gst: bool = True,
    include_monthly_platform_fee: bool = False,
) -> list[dict[str, Any]]:
    """Build side-by-side Marketing vs Utility cost comparison for 100, 1,000, 10,000 recipients."""
    rows: list[dict[str, Any]] = []
    for vol in volumes:
        mkt = estimate_cost(
            mode=SendingMode.META_API,
            recipient_count=vol,
            config=config,
            category=MessageCategory.MARKETING,
            include_gst=include_gst,
            include_monthly_platform_fee=include_monthly_platform_fee,
        )
        util = estimate_cost(
            mode=SendingMode.META_API,
            recipient_count=vol,
            config=config,
            category=MessageCategory.UTILITY,
            include_gst=include_gst,
            include_monthly_platform_fee=include_monthly_platform_fee,
        )
        rows.append(
            {
                "Recipients": vol,
                "Marketing Unit (₹)": round(mkt.unit_meta_rate_inr, 4),
                "Marketing Excl. GST (₹)": mkt.meta_subtotal_inr,
                "Marketing GST (₹)": mkt.gst_amount_inr,
                "Marketing Total (₹)": mkt.total_estimated_inr,
                "Utility Unit (₹)": round(util.unit_meta_rate_inr, 4),
                "Utility Excl. GST (₹)": util.meta_subtotal_inr,
                "Utility GST (₹)": util.gst_amount_inr,
                "Utility Total (₹)": util.total_estimated_inr,
            }
        )
    return rows
