"""Scheduled disruptions. Identical for every coordination strategy."""

from . import config as cfg
from .messages import EVENT, Performative


def event_active(scenario, day):
    if scenario not in cfg.EVENT_WINDOWS:
        return False
    start, end = cfg.EVENT_WINDOWS[scenario]
    return day >= start and (end is None or day <= end)


def apply_events(model):
    scenario = model.config.scenario
    active = event_active(scenario, model.day)

    if scenario == "surge":
        for g in model.generators:
            if g.kind != "household":
                g.surge = cfg.SURGE_FACTOR if active else 1.0
    elif scenario == "contamination":
        for g in model.spike_generators:
            g.forced_segregation = cfg.CONTAMINATION_SPIKE_S if active else None
    elif scenario == "outage":
        model.facilities[0].online = not active
    elif scenario == "demand_drop":
        for user in model.users:
            user.demand_factor = cfg.DEMAND_DROP_FACTOR if active else 1.0
    elif scenario == "home_composting" and active:
        model.set_home_composting(
            max(cfg.SCENARIO_HOME_SHARE, model.config.home_compost_share)
        )

    if scenario in cfg.EVENT_WINDOWS:
        start, end = cfg.EVENT_WINDOWS[scenario]
        label = cfg.SCENARIO_LABELS[scenario]
        if model.day == start:
            model.bus.send("Environment", "community", Performative.INFORM, EVENT, f"{label} starts")
        elif end is not None and model.day == end + 1:
            model.bus.send("Environment", "community", Performative.INFORM, EVENT, f"{label} ends")
