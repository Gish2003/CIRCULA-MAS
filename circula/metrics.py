"""Performance indicators, collected once per simulated day."""

import numpy as np

from .config import QUALITY_PENALTY


def _pct(part, whole, empty=0.0):
    return 100.0 * part / whole if whole > 0 else empty


def diversion_rate(m):
    ledger = m.ledger
    return _pct(ledger.accepted + ledger.home_composted, ledger.generated)


def collection_success(m):
    """Share of waste leaving the source by collection rather than dumping."""
    ledger = m.ledger
    expired = ledger.landfill.get("expired_at_source", 0.0)
    return _pct(ledger.collected, ledger.collected + expired, 100.0)


def weekly_recovery(m):
    """Last 7 days: feedstock accepted vs. accepted + landfilled."""
    accepted = sum(day[0] for day in m.recent_flows)
    lost = sum(day[1] for day in m.recent_flows)
    return _pct(accepted, accepted + lost, 100.0)


def contamination(m):
    return _pct(m.ledger.accepted_contaminant, m.ledger.accepted)


def receiving_use(m):
    return _pct(
        sum(f.received_today for f in m.facilities), sum(f.receive_cap for f in m.facilities)
    )


def processing_use(m):
    return _pct(
        sum(f.active_kg for f in m.facilities), sum(f.process_cap for f in m.facilities)
    )


def backlog(m):
    return sum(g.stock_kg for g in m.generators) + sum(c.load_kg for c in m.collectors)


def quality_index(m):
    """Expected quality of compost made from the feedstock accepted in this run.

    Based on feedstock because most batches started during a run are still
    maturing when it ends. A simulation index, not a laboratory result.
    """
    ledger = m.ledger
    if ledger.accepted <= 0:
        return 0.0
    share = ledger.accepted_contaminant / ledger.accepted
    return 100.0 * max(0.0, 1.0 - QUALITY_PENALTY * share)


def demand_met(m):
    return _pct(m.ledger.sold, m.ledger.demanded)


def unsold(m):
    return sum(f.inventory_kg for f in m.facilities)


def operating_cost(m):
    return m.ledger.transport_cost + m.ledger.processing_cost


def cost_per_kg(m):
    return operating_cost(m) / m.ledger.accepted if m.ledger.accepted > 0 else 0.0


MODEL_REPORTERS = {
    "Day": lambda m: m.day,
    "Diversion rate (%)": diversion_rate,
    "Collection success (%)": collection_success,
    "Weekly recovery (%)": weekly_recovery,
    "Contamination (%)": contamination,
    "Receiving use (%)": receiving_use,
    "Processing use (%)": processing_use,
    "Backlog (kg)": backlog,
    "Quality index": quality_index,
    "Demand met (%)": demand_met,
    "Unsold compost (kg)": unsold,
    "Overflow (kg)": lambda m: m.ledger.overflow,
    "Landfilled (kg)": lambda m: m.ledger.total_landfill,
    "Operating cost (LKR)": operating_cost,
    "Cost per kg (LKR)": cost_per_kg,
    "Segregation (%)": lambda m: 100.0 * float(
        np.mean([g.effective_segregation for g in m.generators])
    ),
}


def recovery_days(series, start, window=14, tolerance=0.10):
    """Days after a disruption until the series is back near its old level.

    series: pandas Series indexed by day. Returns 0 if it never dropped and NaN
    if it had not recovered by the end of the run.
    """
    before = series[(series.index >= start - window) & (series.index < start)]
    threshold = (1.0 - tolerance) * before.mean()
    after = series[series.index >= start]
    low = after[after < threshold]
    if low.empty:
        return 0.0
    back = after[(after.index > low.index[0]) & (after >= threshold)]
    if back.empty:
        return float("nan")
    return float(back.index[0] - start)
