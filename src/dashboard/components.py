"""Reusable SaaS UI components for the WhatsApp Automation Dashboard."""

from __future__ import annotations

import html
from typing import Sequence

import streamlit as st

# Minimal inline monochrome Lucide-style SVGs (no external font or CDN dependency)
ICONS: dict[str, str] = {
    "brand": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>',
    "info": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>',
    "warning": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
    "success": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    "error": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
    "inbox": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/></svg>',
    "users": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "file": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>',
    "shield": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
    "history": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/></svg>',
    "lock": '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>',
}

WORKFLOW_STEPS: list[str] = [
    "Connect",
    "Upload",
    "Validate",
    "Compose",
    "Preview",
    "Review Cost",
    "Confirm & Send",
    "Reports",
]

_TONE_COLOR_VAR: dict[str, str] = {
    "success": "var(--wa-success)",
    "warning": "var(--wa-warning)",
    "error": "var(--wa-error)",
    "info": "var(--wa-info)",
    "accent": "var(--wa-accent)",
    "neutral": "var(--wa-text-muted)",
}


def _render_html(fragment: str) -> None:
    """Render HTML without blank lines or leading indentation (prevents CommonMark code-block parsing)."""
    compact = "".join(line.strip() for line in fragment.splitlines() if line.strip())
    st.markdown(compact, unsafe_allow_html=True)


def _escape_with_br(text: str) -> str:
    """Escape HTML special characters and preserve line breaks using <br> tags."""
    return html.escape(text).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")


def navigate_to(page_label: str) -> None:
    """Safely schedule a sidebar page transition before the radio widget mounts."""
    st.session_state["_pending_nav_page"] = page_label
    st.rerun()


def badge_html(label: str, tone: str = "neutral") -> str:
    safe_tone = tone if tone in _TONE_COLOR_VAR else "neutral"
    return (
        f'<span class="wa-badge wa-badge-{safe_tone}">'
        f'<span class="wa-dot wa-dot-{safe_tone}"></span>'
        f"{html.escape(label)}"
        f"</span>"
    )


def page_header(
    title: str,
    description: str,
    *,
    eyebrow: str | None = None,
    badge_label: str | None = None,
    badge_tone: str = "neutral",
) -> None:
    eyebrow_html = (
        f'<div class="wa-page-eyebrow">{html.escape(eyebrow)}</div>' if eyebrow else ""
    )
    right_html = f"<div>{badge_html(badge_label, badge_tone)}</div>" if badge_label else ""
    _render_html(
        f'<div class="wa-page-header">'
        f"<div>{eyebrow_html}"
        f'<div class="wa-page-title">{html.escape(title)}</div>'
        f'<div class="wa-page-desc">{html.escape(description)}</div>'
        f"</div>{right_html}</div>"
    )


def section_heading(title: str, subtitle: str | None = None) -> None:
    sub_html = f'<div class="wa-section-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    _render_html(
        f'<div class="wa-section-heading">'
        f'<div class="wa-section-title">{html.escape(title)}</div>'
        f"{sub_html}</div>"
    )


def workflow_stepper(active_index: int) -> None:
    """Render the 8-step horizontal workflow indicator (0-indexed)."""
    parts: list[str] = []
    for idx, label in enumerate(WORKFLOW_STEPS):
        if idx < active_index:
            cls = "wa-step wa-step-done"
            num_txt = "✓"
        elif idx == active_index:
            cls = "wa-step wa-step-active"
            num_txt = str(idx + 1)
        else:
            cls = "wa-step"
            num_txt = str(idx + 1)
        parts.append(
            f'<span class="{cls}"><span class="wa-step-num">{num_txt}</span>{html.escape(label)}</span>'
        )
        if idx < len(WORKFLOW_STEPS) - 1:
            parts.append('<span class="wa-step-sep">›</span>')
    _render_html(f'<div class="wa-stepper">{"".join(parts)}</div>')


def kpi_card(
    label: str,
    value: str | int,
    note: str = "",
    *,
    tone: str = "neutral",
    compact: bool = False,
    show_bar: bool = False,
) -> None:
    safe_tone = tone if tone in _TONE_COLOR_VAR else "neutral"
    dot_color = _TONE_COLOR_VAR[safe_tone] if safe_tone != "neutral" else "transparent"
    dot_html = (
        f'<span class="wa-dot wa-dot-{safe_tone}"></span>'
        if safe_tone != "neutral"
        else '<span class="wa-dot" style="background:transparent;"></span>'
    )
    note_html = (
        f'<div class="wa-kpi-note">{html.escape(note)}</div>'
        if note
        else ('<div class="wa-kpi-note wa-kpi-note-empty">&nbsp;</div>' if not compact else "")
    )
    card_cls = "wa-kpi-card wa-kpi-card-compact" if compact else "wa-kpi-card"
    val_cls = "wa-kpi-value wa-kpi-value-sm" if compact else "wa-kpi-value"
    if show_bar and safe_tone != "neutral":
        bar_html = f'<div class="wa-kpi-accent-bar" style="background:{dot_color};"></div>'
    elif not compact:
        bar_html = '<div class="wa-kpi-accent-bar" style="background:transparent;"></div>'
    else:
        bar_html = ""
    _render_html(
        f'<div class="{card_cls}">'
        f'<div class="wa-kpi-main">'
        f'<div class="wa-kpi-top"><span class="wa-kpi-label">{html.escape(label)}</span>{dot_html}</div>'
        f'<div class="{val_cls}">{html.escape(str(value))}</div>'
        f"{note_html}"
        f"</div>"
        f"{bar_html}"
        f"</div>"
    )


def callout(text: str, *, tone: str = "info", title: str | None = None) -> None:
    safe_tone = tone if tone in ("info", "warning", "success", "error") else "info"
    icon = ICONS.get(safe_tone, ICONS["info"])
    title_html = f'<div class="wa-callout-title">{html.escape(title)}</div>' if title else ""
    _render_html(
        f'<div class="wa-callout wa-callout-{safe_tone}">'
        f'<div class="wa-callout-icon">{icon}</div>'
        f"<div>{title_html}<div>{_escape_with_br(text)}</div></div>"
        f"</div>"
    )


def warning_banner(text: str, *, title: str | None = None) -> None:
    callout(text, tone="warning", title=title)


def info_banner(text: str, *, title: str | None = None) -> None:
    callout(text, tone="info", title=title)


def success_banner(text: str, *, title: str | None = None) -> None:
    callout(text, tone="success", title=title)


def error_banner(text: str, *, title: str | None = None) -> None:
    callout(text, tone="error", title=title)


def message_preview_bubble(text: str) -> None:
    _render_html(f'<div class="wa-preview-box">{_escape_with_br(text)}</div>')


def whatsapp_preview(
    text: str,
    *,
    recipient_name: str = "Recipient Preview",
    recipient_number: str = "",
    tag: str | None = None,
    footer_note: str = "Draft preview · Not sent",
) -> None:
    """Render a WhatsApp-style outgoing message bubble preview."""
    initials = "".join(part[0].upper() for part in recipient_name.split()[:2]) or "WA"
    tag_html = badge_html(tag, "accent") if tag else ""
    sub_html = html.escape(recipient_number) if recipient_number else "Personalized draft"
    _render_html(
        f'<div class="wa-chat-shell">'
        f'<div class="wa-chat-header">'
        f'<div class="wa-chat-contact">'
        f'<div class="wa-chat-avatar">{html.escape(initials[:2])}</div>'
        f'<div><div class="wa-chat-name">{html.escape(recipient_name)}</div>'
        f'<div class="wa-chat-sub">{sub_html}</div></div>'
        f"</div>"
        f"<div>{tag_html}</div>"
        f"</div>"
        f'<div class="wa-chat-body">'
        f'<div class="wa-chat-bubble">{_escape_with_br(text)}'
        f'<div class="wa-chat-meta">{html.escape(footer_note)}</div></div>'
        f"</div>"
        f"</div>"
    )


def mode_card(
    title: str,
    subtitle: str,
    *,
    badge_label: str,
    badge_tone: str,
    is_active: bool,
    bullets: Sequence[str],
) -> None:
    active_cls = "wa-mode-card wa-mode-card-active" if is_active else "wa-mode-card"
    items_html = "".join(f"<li>{html.escape(b)}</li>" for b in bullets)
    _render_html(
        f'<div class="{active_cls}">'
        f'<div class="wa-mode-card-head">'
        f'<div class="wa-mode-card-title">{html.escape(title)}</div>'
        f"{badge_html(badge_label, badge_tone)}"
        f"</div>"
        f'<div class="wa-mode-card-sub">{html.escape(subtitle)}</div>'
        f'<ul class="wa-mode-list">{items_html}</ul>'
        f"</div>"
    )


def empty_state(title: str, description: str, *, icon: str = "inbox") -> None:
    svg = ICONS.get(icon, ICONS["inbox"])
    _render_html(
        f'<div class="wa-empty-state">'
        f'<div class="wa-empty-icon">{svg}</div>'
        f'<div class="wa-empty-title">{html.escape(title)}</div>'
        f'<div class="wa-empty-desc">{html.escape(description)}</div>'
        f"</div>"
    )


def placeholder_chips(headers: Sequence[str]) -> None:
    chips = "".join(f'<span class="wa-chip">{{{html.escape(h)}}}</span>' for h in headers)
    _render_html(f'<div class="wa-chip-group">{chips}</div>')


def kv_card(rows: Sequence[tuple[str, str]]) -> None:
    inner = "".join(
        f'<div class="wa-kv-row"><span class="wa-kv-key">{html.escape(k)}</span>'
        f'<span class="wa-kv-val">{html.escape(v)}</span></div>'
        for k, v in rows
    )
    _render_html(f'<div class="wa-surface-card">{inner}</div>')
