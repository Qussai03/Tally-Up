from __future__ import annotations

import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from categorizer import CATEGORIES

PIE_CATEGORIES = [c for c in CATEGORIES if c != "credit card payment"]

_META_COLORS = {
    "other": (0.78, 0.78, 0.78),
    "travel": (0.10, 0.14, 0.33),
    "transfers": (0.98, 0.85, 0.55),
}
_PALETTE = plt.get_cmap("tab10").colors
CATEGORY_COLORS = {
    cat: _PALETTE[i % len(_PALETTE)]
    for i, cat in enumerate(c for c in PIE_CATEGORIES if c not in _META_COLORS)
}
CATEGORY_COLORS.update(_META_COLORS)

_MIN_PCT_LABEL = 5.0

_MAX_INCOME_SLICES = 8
_OTHER_SOURCES_LABEL = "Other sources"
_OTHER_SOURCES_COLOR = (0.6, 0.6, 0.6)
_TRANSFERS_LABEL = "Transfers"

_TRANSFER_SOURCES = {
    "ZELLE": "Zelle",
    "VENMO": "Venmo",
    "CASH APP": "Cash App",
    "PAYPAL": "PayPal",
}


def _is_dark(rgb: tuple[float, float, float]) -> bool:
    r, g, b = rgb
    return 0.299 * r + 0.587 * g + 0.114 * b < 0.3


def _render_donut(
    values,
    colors,
    legend_labels: list[str],
    legend_title: str,
    title: str,
    out_path: str,
) -> None:
    fig, ax = plt.subplots(figsize=(9, 6))

    def autopct(pct: float) -> str:
        return f"{pct:.0f}%" if pct >= _MIN_PCT_LABEL else ""

    wedges, _texts, pct_labels = ax.pie(
        values,
        colors=colors,
        autopct=autopct,
        startangle=90,
        counterclock=False,
        pctdistance=0.75,
        wedgeprops={"width": 0.55, "edgecolor": "white", "linewidth": 1.5},
    )
    for label, color in zip(pct_labels, colors):
        if _is_dark(color):
            label.set_color("white")
    ax.legend(
        wedges,
        legend_labels,
        title=legend_title,
        loc="center left",
        bbox_to_anchor=(1.0, 0.5),
        frameon=False,
    )
    ax.set_title(title, fontsize=13)
    ax.axis("equal")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _hex(rgb: tuple[float, float, float]) -> str:
    return "#%02x%02x%02x" % tuple(int(round(255 * c)) for c in rgb)


CATEGORY_COLORS_HEX = {cat: _hex(rgb) for cat, rgb in CATEGORY_COLORS.items()}


def is_refund(df: pd.DataFrame) -> pd.Series:
    return ~df["is_outflow"] & df["on_card"] & (df["category"] != "credit card payment")


def is_transfer_in(df: pd.DataFrame) -> pd.Series:
    return ~df["is_outflow"] & ~df["on_card"] & (df["category"] == "transfers")


def _net_spending(df: pd.DataFrame) -> pd.Series:
    rows = df[(df["is_outflow"] | is_refund(df)) & df["category"].isin(PIE_CATEGORIES)]
    return (-rows["amount"]).groupby(rows["category"]).sum().round(2)


def spending_breakdown(df: pd.DataFrame) -> pd.Series:
    totals = _net_spending(df)
    return totals[totals > 0].sort_values(ascending=False)


def over_refunded(df: pd.DataFrame) -> pd.Series:
    totals = _net_spending(df)
    return totals[totals < 0].sort_values()


def over_refunded_note(df: pd.DataFrame) -> str | None:
    parts = [
        f"{cat.capitalize()}: ${-amt:,.2f} more refunded than spent"
        for cat, amt in over_refunded(df).items()
    ]
    return f"Not in the pie: {'; '.join(parts)}" if parts else None


def income_breakdown(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    inflow = df[~df["is_outflow"] & ~df["on_card"]].copy()
    inflow["received"] = inflow["amount"].abs()
    inflow["source"] = inflow["merchant"].map(_income_source)
    inflow.loc[is_transfer_in(inflow), "source"] = _TRANSFERS_LABEL
    totals = inflow.groupby("source")["received"].sum()
    totals = totals[totals > 0].sort_values(ascending=False)
    if len(totals) <= _MAX_INCOME_SLICES:
        return totals, totals
    head = totals.iloc[: _MAX_INCOME_SLICES - 1]
    tail = totals.iloc[_MAX_INCOME_SLICES - 1 :].sum()
    plotted = pd.concat([head, pd.Series({_OTHER_SOURCES_LABEL: tail})])
    return totals, plotted


def income_colors(labels) -> list[tuple[float, float, float]]:
    colors, next_color = [], 0
    for label in labels:
        if label == _OTHER_SOURCES_LABEL:
            colors.append(_OTHER_SOURCES_COLOR)
        elif label == _TRANSFERS_LABEL:
            colors.append(CATEGORY_COLORS["transfers"])
        else:
            colors.append(_PALETTE[next_color % len(_PALETTE)])
            next_color += 1
    return colors


def income_colors_hex(labels) -> list[str]:
    return [_hex(rgb) for rgb in income_colors(labels)]


def build_pie(
    df: pd.DataFrame,
    period_label: str,
    start,
    end,
    out_path: str,
    slice_label: str | None = None,
) -> tuple[str | None, dict[str, float]]:
    totals = spending_breakdown(df)

    breakdown = {cat: round(amt, 2) for cat, amt in totals.items()}
    if totals.empty:
        return None, breakdown

    total = totals.sum()
    date_range = f"{start.strftime('%b %d, %Y')} – {end.strftime('%b %d, %Y')}"
    colors = [CATEGORY_COLORS[cat] for cat in totals.index]
    legend_labels = [
        f"{cat.capitalize()}  —  ${amt:,.2f}  ({amt / total * 100:.0f}%)"
        for cat, amt in totals.items()
    ]
    slice_part = f" ({slice_label})" if slice_label else ""
    title = (
        f"Spending by category{slice_part} — {period_label}\n"
        f"{date_range}   •   ${total:,.2f} total"
    )
    if note := over_refunded_note(df):
        title += f"\n{note}"
    _render_donut(totals.values, colors, legend_labels, "Category", title, out_path)
    return out_path, breakdown


def _income_source(merchant_key: str) -> str:
    for token, label in _TRANSFER_SOURCES.items():
        if token in merchant_key:
            return label
    cleaned = re.sub(r"\s*PPD ID:?\s*$", "", merchant_key).strip()
    return cleaned.title()


def build_income_pie(
    df: pd.DataFrame,
    period_label: str,
    start,
    end,
    out_path: str,
    slice_label: str | None = None,
) -> tuple[str | None, dict[str, float]]:
    totals, plotted_series = income_breakdown(df)

    breakdown = {src: round(amt, 2) for src, amt in totals.items()}
    if totals.empty:
        return None, breakdown

    plotted = list(plotted_series.items())
    values = [amt for _, amt in plotted]
    total = sum(values)
    colors = income_colors(plotted_series.index)

    date_range = f"{start.strftime('%b %d, %Y')} – {end.strftime('%b %d, %Y')}"
    legend_labels = [
        f"{src}  —  ${amt:,.2f}  ({amt / total * 100:.0f}%)"
        for src, amt in plotted
    ]
    slice_part = f" ({slice_label})" if slice_label else ""
    title = (
        f"Income by source{slice_part} — {period_label}\n"
        f"{date_range}   •   ${total:,.2f} total"
    )
    _render_donut(values, colors, legend_labels, "Source", title, out_path)
    return out_path, breakdown
