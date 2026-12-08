"""Tables and figures from the experiment results.

    python -m experiments.analyze
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from circula import SCENARIOS, STRATEGIES  # noqa: E402
from circula.config import EVENT_WINDOWS, SCENARIO_LABELS  # noqa: E402
from circula.metrics import recovery_days  # noqa: E402

RESULTS = Path(__file__).resolve().parents[1] / "results"
FIGURES = RESULTS / "figures"
COLOURS = {"fixed": "#9ca3af", "centralized": "#f59e0b", "decentralized": "#059669"}

METRICS = [
    "Diversion rate (%)",
    "Collection success (%)",
    "Contamination (%)",
    "Processing use (%)",
    "Backlog (kg)",
    "Quality index",
    "Demand met (%)",
    "Unsold compost (kg)",
    "Overflow (kg)",
    "Landfilled (kg)",
    "Cost per kg (LKR)",
]
# averaged over the whole run (the others are cumulative, so use the final day)
DAILY_AVERAGES = ["Processing use (%)", "Backlog (kg)", "Unsold compost (kg)"]
# disruptions that interrupt waste recovery itself
RECOVERY_SCENARIOS = ("surge", "contamination", "outage")


def per_run(data):
    """One row per run."""
    keys = ["strategy", "scenario_name", "seed"]
    ordered = data.sort_values("Step")
    result = ordered.groupby(keys)[METRICS].last()
    days = ordered[ordered["Step"] > 0]
    result[DAILY_AVERAGES] = days.groupby(keys)[DAILY_AVERAGES].mean()

    recovery = {}
    for key, run in days.groupby(keys):
        scenario = key[1]
        if scenario in RECOVERY_SCENARIOS:
            series = run.set_index("Step")["Weekly recovery (%)"]
            recovery[key] = recovery_days(series, EVENT_WINDOWS[scenario][0])
    result["Recovery time (days)"] = pd.Series(recovery)
    return result.reset_index()


def summary_table(runs):
    """Mean, standard deviation and 95% confidence half-width."""
    long = runs.melt(["strategy", "scenario_name", "seed"], var_name="metric")
    table = long.groupby(["scenario_name", "metric", "strategy"])["value"].agg(
        ["mean", "std", "count"]
    )
    table["ci95"] = 1.96 * table["std"] / np.sqrt(table["count"])
    return table.round(2)


def boxplots(runs, metric, filename):
    figure, axes = plt.subplots(2, 3, figsize=(11, 6.5), sharey=True)
    for axis, scenario in zip(axes.flat, SCENARIOS):
        subset = runs[runs["scenario_name"] == scenario]
        boxes = axis.boxplot(
            [subset[subset["strategy"] == s][metric].dropna() for s in STRATEGIES],
            patch_artist=True,
        )
        for patch, strategy in zip(boxes["boxes"], STRATEGIES):
            patch.set_facecolor(COLOURS[strategy])
        axis.set_xticklabels([s[:7] + "." for s in STRATEGIES])
        axis.set_title(SCENARIO_LABELS[scenario], fontsize=10)
        axis.grid(axis="y", alpha=0.3)
    figure.suptitle(f"{metric} by strategy and scenario")
    figure.tight_layout()
    figure.savefig(FIGURES / filename, dpi=150)
    plt.close(figure)


def timeseries(data, metric, filename):
    figure, axes = plt.subplots(2, 3, figsize=(12, 6.5), sharex=True, sharey=True)
    for axis, scenario in zip(axes.flat, SCENARIOS):
        subset = data[(data["scenario_name"] == scenario) & (data["Step"] > 0)]
        for strategy in STRATEGIES:
            stats = subset[subset["strategy"] == strategy].groupby("Step")[metric].agg(
                ["mean", "std"]
            )
            axis.plot(stats.index, stats["mean"], color=COLOURS[strategy], label=strategy)
            axis.fill_between(
                stats.index, stats["mean"] - stats["std"], stats["mean"] + stats["std"],
                color=COLOURS[strategy], alpha=0.18, linewidth=0,
            )
        if scenario in EVENT_WINDOWS:
            start, end = EVENT_WINDOWS[scenario]
            axis.axvspan(start, end or 150, color="#fee2e2", zorder=0)
        axis.set_title(SCENARIO_LABELS[scenario], fontsize=10)
        axis.grid(alpha=0.3)
    axes[0, 0].legend(fontsize=8)
    figure.supxlabel("Day")
    figure.suptitle(f"{metric}: mean ± 1 std (shaded red: disruption)")
    figure.tight_layout()
    figure.savefig(FIGURES / filename, dpi=150)
    plt.close(figure)


def sweep_figure(sweeps, metric, filename):
    parameters = list(sweeps["parameter"].unique())
    figure, axes = plt.subplots(2, 3, figsize=(12, 6.5))
    for axis, parameter in zip(axes.flat, parameters):
        subset = sweeps[sweeps["parameter"] == parameter]
        for strategy in STRATEGIES:
            stats = subset[subset["strategy"] == strategy].groupby("value")[metric].agg(
                ["mean", "std"]
            )
            axis.errorbar(
                stats.index, stats["mean"], yerr=stats["std"], marker="o", capsize=3,
                color=COLOURS[strategy], label=strategy,
            )
        axis.set_xlabel(parameter.replace("_", " "))
        axis.grid(alpha=0.3)
    for axis in axes.flat[len(parameters):]:
        axis.axis("off")
    axes[0, 0].legend(fontsize=8)
    figure.suptitle(f"Sensitivity of {metric} (normal scenario)")
    figure.tight_layout()
    figure.savefig(FIGURES / filename, dpi=150)
    plt.close(figure)


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(RESULTS / "comparison.csv")
    runs = per_run(data)
    runs.to_csv(RESULTS / "runs.csv", index=False)
    table = summary_table(runs)
    table.to_csv(RESULTS / "summary.csv")

    for metric, name in [
        ("Diversion rate (%)", "diversion"),
        ("Demand met (%)", "demand_met"),
        ("Landfilled (kg)", "landfilled"),
        ("Cost per kg (LKR)", "cost"),
    ]:
        boxplots(runs, metric, f"box_{name}.png")
    timeseries(data, "Weekly recovery (%)", "series_recovery.png")
    timeseries(data, "Backlog (kg)", "series_backlog.png")
    timeseries(data, "Unsold compost (kg)", "series_unsold.png")

    sweeps = pd.read_csv(RESULTS / "sweeps.csv")
    sweep_figure(sweeps, "Diversion rate (%)", "sweep_diversion.png")
    sweep_figure(sweeps, "Demand met (%)", "sweep_demand.png")

    means = table["mean"].unstack("strategy")[list(STRATEGIES)]
    shown = ["Diversion rate (%)", "Demand met (%)", "Cost per kg (LKR)", "Recovery time (days)"]
    print(means[means.index.get_level_values("metric").isin(shown)].to_string())
    print(f"\nTables in {RESULTS}, figures in {FIGURES}")


if __name__ == "__main__":
    main()
