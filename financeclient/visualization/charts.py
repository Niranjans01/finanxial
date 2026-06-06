# client/visualization/charts.py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from api import client


def _pounds(pence):
    return pence / 100


def _currency_axis(value, _pos):
    return f"£{value:,.2f}"


def category_chart(start_date=None, end_date=None, view="expense"):
    if view == "net":
        fig, ax = plt.subplots(figsize=(8, 3))
        ax.text(
            0.5,
            0.5,
            "Net view is available on the Timeline tab",
            ha="center",
            va="center",
            transform=ax.transAxes,
        )
        ax.axis("off")
        fig.tight_layout()
        return fig

    direction = "income" if view == "income" else "expense"
    data = client.get_category_summary(start_date, end_date, direction)
    label = "Earnings" if direction == "income" else "Spending"
    fig, ax = plt.subplots(figsize=(8, max(3, len(data) * 0.5)))
    if not data:
        ax.text(
            0.5,
            0.5,
            "No transactions in this period",
            ha="center",
            va="center",
            transform=ax.transAxes,
        )
        ax.axis("off")
        fig.tight_layout()
        return fig
    categories = [d["category"] for d in data]
    amounts = [_pounds(d["total_pence"]) for d in data]
    colors = plt.cm.Set2.colors
    bars = ax.barh(
        categories, amounts, color=[colors[i % len(colors)] for i in range(len(data))]
    )
    for bar, amt in zip(bars, amounts):
        ax.text(
            bar.get_width() + max(amounts) * 0.01,
            bar.get_y() + bar.get_height() / 2,
            f"£{amt:.2f}",
            va="center",
            fontsize=9,
        )
    ax.set_xlabel(f"Total {label.lower()} (£)")
    ax.xaxis.set_major_formatter(FuncFormatter(_currency_axis))
    ax.set_title(f"{label} by category")
    ax.invert_yaxis()
    fig.tight_layout()
    return fig


def timeline_chart(group_by="month", start_date=None, end_date=None, view="expense"):
    data = client.get_date_summary(group_by, start_date, end_date)
    fig, ax = plt.subplots(figsize=(9, 4))
    if not data:
        ax.text(
            0.5,
            0.5,
            "No transactions in this period",
            ha="center",
            va="center",
            transform=ax.transAxes,
        )
        ax.axis("off")
        fig.tight_layout()
        return fig
    periods = [d["period"] for d in data]
    if "expense_pence" in data[0] and "income_pence" in data[0]:
        fields = {
            "expense": ("expense_pence", "Expenses", "#C44E52"),
            "income": ("income_pence", "Earnings", "#4C956C"),
            "net": ("net_pence", "Net", "#185FA5"),
        }
        field, label, color = fields.get(view, fields["expense"])
        amounts = [_pounds(d[field] or 0) for d in data]
        ax.plot(periods, amounts, marker="o", linewidth=2, color=color, label=label)
        if view == "net":
            ax.axhline(0, color="#888888", linewidth=1)
        ax.legend()
    else:
        amounts = [_pounds(d["total_pence"]) for d in data]
        ax.plot(periods, amounts, marker="o", linewidth=2, color="#185FA5")
        ax.fill_between(periods, amounts, alpha=0.15, color="#185FA5")
    ax.set_xticks(range(len(periods)))
    ax.set_xticklabels(periods, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("Amount (£)")
    ax.yaxis.set_major_formatter(FuncFormatter(_currency_axis))
    title = {"expense": "Expenses", "income": "Earnings", "net": "Net"}.get(view, "Expenses")
    ax.set_title(f"{title} over time (by {group_by})")
    fig.tight_layout()
    return fig
