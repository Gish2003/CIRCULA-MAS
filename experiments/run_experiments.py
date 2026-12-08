"""Repeated runs for the report.

    python -m experiments.run_experiments            # 20 seeds
    python -m experiments.run_experiments --quick    # 3 seeds

Writes results/comparison.csv (daily data) and results/sweeps.csv (final day).
"""

import argparse
from pathlib import Path

import pandas as pd
from mesa.batchrunner import batch_run

from circula import SCENARIOS, STRATEGIES, CirculaModel

RESULTS = Path(__file__).resolve().parents[1] / "results"

SWEEPS = {
    "segregation_level": [0.4, 0.55, 0.7, 0.85, 0.95],
    "collector_capacity": [150, 200, 300, 400],
    "capacity_multiplier": [0.6, 0.8, 1.0, 1.2],
    "demand_multiplier": [0.4, 0.7, 1.0, 1.3],
    "home_compost_share": [0.0, 0.25, 0.5, 0.75],
}


def run(parameters, seeds, period, processes):
    rows = batch_run(
        CirculaModel,
        parameters=parameters,
        rng=seeds,                    # the same seeds for every combination
        max_steps=150,
        data_collection_period=period,
        number_processes=processes,
    )
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true", help="3 seeds instead of 20")
    parser.add_argument("--processes", type=int, default=1)
    args = parser.parse_args()

    seeds = list(range(1, 4 if args.quick else 21))
    RESULTS.mkdir(exist_ok=True)

    print("Strategy x scenario comparison")
    comparison = run(
        {"strategy": list(STRATEGIES), "scenario_name": list(SCENARIOS)},
        seeds, 1, args.processes,
    )
    comparison.to_csv(RESULTS / "comparison.csv", index=False)

    frames = []
    for parameter, values in SWEEPS.items():
        print(f"Sweep: {parameter}")
        frame = run(
            {"strategy": list(STRATEGIES), parameter: values}, seeds, -1, args.processes
        )
        frame["parameter"] = parameter
        frame["value"] = frame.pop(parameter)
        frames.append(frame)
    pd.concat(frames, ignore_index=True).to_csv(RESULTS / "sweeps.csv", index=False)
    print(f"Saved to {RESULTS}")


if __name__ == "__main__":
    main()
