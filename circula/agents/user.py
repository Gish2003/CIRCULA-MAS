"""Compost user: farmer, nursery, garden, landscaper."""

import math

import mesa

from .. import config as cfg
from ..geometry import distance_km


class CompostUserAgent(mesa.Agent):
    def __init__(self, model, spec, rng):
        super().__init__(model)
        self.name = spec["name"]
        self.pos = spec["pos"]
        self.base_demand = spec["base_demand"]
        self.min_quality = spec["min_quality"]
        self.wtp = spec["wtp"]              # willingness to pay, LKR/kg
        self.max_wtp = spec["wtp"] * 1.15
        self.stream = rng
        self.demand_factor = 1.0
        self.need_kg = 0.0
        self.bought_kg = 0.0

    def season(self, day):
        peaks = sum(
            math.exp(-(((day - peak) / cfg.SEASON_WIDTH) ** 2)) for peak in cfg.SEASON_PEAKS
        )
        return 1.0 + cfg.SEASON_HEIGHT * peaks

    def update_demand(self):
        daily = (
            self.base_demand
            * self.season(self.model.day)
            * self.demand_factor
            * self.model.config.demand_multiplier
            * self.stream.uniform(0.8, 1.2)
        )
        self.model.ledger.demanded += daily
        cap = self.base_demand * cfg.NEED_CAP_DAYS
        self.need_kg = min(cap, self.need_kg + daily)

    def wants_to_buy(self):
        return self.need_kg >= cfg.MIN_ORDER_KG

    def suits(self, facility):
        return facility.inventory_kg >= 1.0 and facility.inventory_quality >= self.min_quality

    def offer_cost(self, facility):
        """Price plus transport: lower is better."""
        return facility.price + cfg.TRANSPORT_PER_KM * distance_km(self.pos, facility.pos)

    def urgency(self):
        return min(1.0, self.need_kg / (self.base_demand * cfg.NEED_CAP_DAYS))

    def bid(self, facility):
        """Offer more than list price when the need is pressing."""
        return facility.price + max(0.0, self.wtp - facility.price) * self.urgency()

    def had_shortfall(self):
        self.wtp = min(self.max_wtp, self.wtp * 1.02)
