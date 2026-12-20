from pathlib import Path
from typing import Any
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from app.utils.helpers import generate_unique_filename
from app.utils.logger import get_logger

logger = get_logger("chart_generator")

PALETTE = ["#4F46E5", "#0EA5E9", "#10B981", "#F59E0B", "#EF4444", "#8B5CF6", "#EC4899", "#14B8A6"]


def generate_charts(
    analysis: dict[str, Any],
    charts_dir: str | Path,
    requested_types: list[str] | None = None,
) -> list[dict[str, str]]:
    """Generate Matplotlib PNG charts from analysis results and return metadata list."""
    out_dir = Path(charts_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    types = set(requested_types or ["bar", "pie", "line"])
    generated: list[dict[str, str]] = []

    cat = analysis.get("category_breakdown")
    trend = analysis.get("trend_data")

    # 1. Bar Chart
    if "bar" in types and cat and cat.get("labels"):
        fig, ax = plt.subplots(figsize=(7.5, 4.0), dpi=150)
        labels = [lbl[:18] + "..." if len(lbl) > 18 else lbl for lbl in cat["labels"]]
        values = cat["values"]
        bars = ax.bar(labels, values, color=PALETTE[: len(labels)], edgecolor="none", width=0.6)
        ax.set_title(
            f"{cat['metric_column']} by {cat['category_column']}",
            fontsize=12,
            fontweight="bold",
            pad=12,
            color="#1E293B",
        )
        ax.set_ylabel(cat["metric_column"], fontsize=10, color="#475569")
        ax.grid(axis="y", linestyle="--", alpha=0.4)
        ax.set_axisbelow(True)
        plt.xticks(rotation=25, ha="right", fontsize=8.5)
        for bar in bars:
            h = bar.get_height()
            ax.annotate(
                f"{h:,.1f}",
                xy=(bar.get_x() + bar.get_width() / 2, h),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=7.5,
                color="#334155",
            )
        plt.tight_layout()
        filename = generate_unique_filename("chart_bar", "png")
        filepath = out_dir / filename
        fig.savefig(filepath, bbox_inches="tight")
        plt.close(fig)
        generated.append({"type": "bar", "title": f"{cat['metric_column']} by {cat['category_column']}", "path": str(filepath)})

    # 2. Pie Chart (only if positive values exist)
    if "pie" in types and cat and cat.get("labels"):
        positive_pairs = [(l, v) for l, v in zip(cat["labels"], cat["values"]) if v > 0]
        if positive_pairs:
            p_labels = [p[0][:18] for p in positive_pairs[:7]]
            p_values = [p[1] for p in positive_pairs[:7]]
            fig, ax = plt.subplots(figsize=(6.5, 4.2), dpi=150)
            ax.pie(
                p_values,
                labels=p_labels,
                autopct="%1.1f%%",
                startangle=140,
                colors=PALETTE[: len(p_labels)],
                textprops={"fontsize": 8.5, "color": "#1E293B"},
            )
            ax.set_title(
                f"Share of {cat['metric_column']} by {cat['category_column']}",
                fontsize=12,
                fontweight="bold",
                pad=12,
                color="#1E293B",
            )
            plt.tight_layout()
            filename = generate_unique_filename("chart_pie", "png")
            filepath = out_dir / filename
            fig.savefig(filepath, bbox_inches="tight")
            plt.close(fig)
            generated.append({"type": "pie", "title": f"Distribution by {cat['category_column']}", "path": str(filepath)})

    # 3. Line Chart
    if "line" in types and trend and trend.get("labels"):
        fig, ax = plt.subplots(figsize=(7.5, 4.0), dpi=150)
        ax.plot(
            trend["labels"],
            trend["values"],
            marker="o",
            linewidth=2.2,
            markersize=5,
            color="#4F46E5",
        )
        ax.fill_between(range(len(trend["labels"])), trend["values"], alpha=0.12, color="#4F46E5")
        ax.set_title(
            f"{trend['metric_column']} Trend Over {trend['date_column']}",
            fontsize=12,
            fontweight="bold",
            pad=12,
            color="#1E293B",
        )
        ax.set_ylabel(trend["metric_column"], fontsize=10, color="#475569")
        ax.grid(True, linestyle="--", alpha=0.4)
        plt.xticks(rotation=30, ha="right", fontsize=8)
        plt.tight_layout()
        filename = generate_unique_filename("chart_line", "png")
        filepath = out_dir / filename
        fig.savefig(filepath, bbox_inches="tight")
        plt.close(fig)
        generated.append({"type": "line", "title": f"{trend['metric_column']} Trend", "path": str(filepath)})

    logger.info("Generated %d chart(s) in %s", len(generated), out_dir)
    return generated
