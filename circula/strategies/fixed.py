"""Baseline: fixed zones, daily rounds, fixed facility, no negotiation.

The plan is a sensible one made in advance (balanced zones, cleanest zone to the
strict facility) but it never changes when conditions do.
"""

import math

from .. import config as cfg
from ..geometry import distance_km
from ..messages import COMPOST, DELIVERY, PICKUP, Performative
from .base import Strategy

# Standing compost supply contracts: user name -> facility index
SUPPLY_CONTRACTS = {
    "Paddy farmer": 1,
    "Plant nursery": 0,
    "Community garden": 1,
    "Landscaper": 1,
    "Home gardeners": 0,
}


class FixedStrategy(Strategy):
    def __init__(self, model):
        super().__init__(model)
        collectors = model.collectors
        self.zones = self._balanced_zones(model.generators, len(collectors))

        self.facility_of = self._plan_deliveries()
        self.user_facility = self._plan_supply()

    def _plan_deliveries(self):
        """The cleanest third of the zones goes to the strict facility (A)."""
        facilities = self.model.facilities

        def dirtiness(index):
            zone = self.zones[index]
            if not zone:
                return float("inf")
            weights = [g.profile["base_kg"] for g in zone]
            return sum(
                (1 - g.base_segregation) * w for g, w in zip(zone, weights)
            ) / sum(weights)

        ordered = sorted(range(len(self.zones)), key=dirtiness)
        # a single truck serves everyone, so it uses the larger sorting facility
        strict = round(len(ordered) / 3) if len(ordered) > 1 else 0
        others = facilities[1:] or facilities
        plan = {}
        for rank, index in enumerate(ordered):
            facility = facilities[0] if rank < strict else others[(rank - strict) % len(others)]
            plan[self.model.collectors[index].name] = facility
        return plan

    def _plan_supply(self):
        """Contracts as listed; users or facilities not listed are shared out in turn."""
        facilities = self.model.facilities
        plan = {}
        for index, user in enumerate(self.model.users):
            if len(facilities) == 2 and user.name in SUPPLY_CONTRACTS:
                plan[user.name] = facilities[SUPPLY_CONTRACTS[user.name]]
            else:
                plan[user.name] = facilities[index % len(facilities)]
        return plan

    @staticmethod
    def _balanced_zones(generators, count):
        """Neighbouring sectors of the town with similar expected waste."""
        ordered = sorted(generators, key=lambda g: math.atan2(g.pos[1] - 10, g.pos[0] - 10))
        total = sum(g.profile["base_kg"] for g in ordered)
        zones = [[] for _ in range(count)]
        done = 0.0
        for g in ordered:
            weight = g.profile["base_kg"]
            zones[min(count - 1, int(count * (done + weight / 2) / total))].append(g)
            done += weight
        return zones

    def match_pickups(self):
        for index, collector in enumerate(self.model.collectors):
            todo = [g for g in self.zones[index] if g.stock_kg > 0]
            while todo:
                nearest = min(todo, key=lambda g: distance_km(collector.location, g.pos))
                todo.remove(nearest)
                if collector.can_reach(nearest):
                    kg = self.model.pickup(collector, nearest, collector.free_kg)
                    self.model.bus.send(
                        collector, nearest, Performative.INFORM, PICKUP,
                        f"scheduled pickup of {kg:.0f} kg",
                    )

    def arrange_deliveries(self):
        for collector in self.model.collectors:
            facility = self.facility_of[collector.name]
            for parcel in list(collector.parcels):
                result = self.model.deliver(collector, parcel, facility, parcel.kg)
                if parcel.kg > 1e-9:
                    # No alternative arrangement: the remainder is landfilled.
                    self.model.discard(collector, parcel, result)
                    self.model.bus.send(
                        facility, collector, Performative.REJECT, DELIVERY,
                        f"load from {parcel.source.name} not taken ({result}), landfilled",
                    )

    def distribute_compost(self):
        for user in self.model.users:
            facility = self.user_facility[user.name]
            if not (user.wants_to_buy() and user.suits(facility)):
                continue
            if cfg.BASE_PRICE <= user.wtp:
                kg = self.model.sell(facility, user, user.need_kg)
                self.model.bus.send(
                    facility, user, Performative.CONFIRM, COMPOST,
                    f"sold {kg:.0f} kg at fixed price {cfg.BASE_PRICE:.0f}",
                )
