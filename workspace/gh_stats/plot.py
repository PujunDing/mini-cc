"""Matplotlib-based charting for GitHub star trends."""

import matplotlib
matplotlib.use("Agg")  # non-interactive backend

import matplotlib.pyplot as plt
import numpy as np

from gh_stats.api import get_repo_stats


def plot_star_comparison(repos: list[dict], output_path: str = "stars.png"):
    """Generate a grouped bar chart comparing stars, forks, and open issues.

    Args:
        repos: List of repo stat dicts (from get_repo_stats).
        output_path: File path to save the chart.
    """
    names = [r["full_name"] for r in repos]
    stars = [r["stars"] for r in repos]
    forks = [r["forks"] for r in repos]
    issues = [r["open_issues"] for r in repos]

    x = np.arange(len(names))
    width = 0.25

    fig, ax = plt.subplots(figsize=(10, 6))

    bars1 = ax.bar(x - width, stars, width, label="Stars ⭐", color="#f1c40f")
    bars2 = ax.bar(x, forks, width, label="Forks 🍴", color="#3498db")
    bars3 = ax.bar(x + width, issues, width, label="Open Issues 🐛", color="#e74c3c")

    # Annotate bars with values
    def _annotate(bars):
        for bar in bars:
            height = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                height + max(stars) * 0.01,
                f"{height:,}",
                ha="center",
                va="bottom",
                fontsize=8,
                rotation=90,
            )

    _annotate(bars1)
    _annotate(bars2)
    _annotate(bars3)

    ax.set_xlabel("Repository")
    ax.set_ylabel("Count")
    ax.set_title("GitHub Repository Stats Comparison")
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontsize=9)
    ax.legend()
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close(fig)

    return output_path
