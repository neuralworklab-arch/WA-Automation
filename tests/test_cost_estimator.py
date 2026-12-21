"""Unit tests for the Cost Estimation Engine."""

from __future__ import annotations

from src.core.models import MessageCategory, SendingMode
from src.messaging.cost_estimator import build_comparison_table, estimate_cost


def test_meta_india_marketing_and_utility_rates(pricing_config):
    mkt_1000 = estimate_cost(
        mode=SendingMode.META_API,
        recipient_count=1000,
        config=pricing_config,
        category=MessageCategory.MARKETING,
        include_gst=True,
    )
    assert mkt_1000.meta_subtotal_inr == 863.10
    assert mkt_1000.total_estimated_inr == 1018.46

    util_10000 = estimate_cost(
        mode=SendingMode.META_API,
        recipient_count=10000,
        config=pricing_config,
        category=MessageCategory.UTILITY,
        include_gst=True,
    )
    assert util_10000.meta_subtotal_inr == 1150.00
    assert util_10000.total_estimated_inr == 1357.00


def test_service_free_allowance_and_free_entry_points(pricing_config):
    est = estimate_cost(
        mode=SendingMode.META_API,
        recipient_count=1200,
        config=pricing_config,
        category=MessageCategory.SERVICE,
        include_gst=False,
        apply_service_free_allowance=True,
        free_entry_point_count=100,
    )
    assert est.free_allowance_applied == 1100
    assert est.billable_count == 100
    assert est.meta_subtotal_inr == 11.50


def test_comparison_table_volumes(pricing_config):
    table = build_comparison_table(pricing_config, include_gst=True)
    assert [row["Recipients"] for row in table] == [100, 1000, 10000]
    assert table[0]["Marketing Total (₹)"] == 101.85
    assert table[0]["Utility Total (₹)"] == 13.57
    assert table[2]["Marketing Total (₹)"] == 10184.58
    assert table[2]["Utility Total (₹)"] == 1357.00


def test_playwright_zero_meta_charge(pricing_config):
    est = estimate_cost(
        mode=SendingMode.PLAYWRIGHT_WEB,
        recipient_count=5000,
        config=pricing_config,
    )
    assert est.total_estimated_inr == 0.0
    assert est.billable_count == 0
    assert "infrastructure" in est.notes.lower()
