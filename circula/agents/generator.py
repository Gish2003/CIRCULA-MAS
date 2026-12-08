"""Waste generator: household, restaurant or market."""

import mesa
import numpy as np

from .. import config as cfg


class GeneratorAgent(mesa.Agent):
    def __init__(self, model, name, kind, pos, segregation, responsiveness, rng):
        super().__init__(model)
        self.name = name
        self.kind = kind
        self.pos = pos
        self.profile = cfg.GENERATOR_PROFILES[kind]
        self.base_segregation = segregation
        self.segregation = segregation
        self.responsiveness = responsiveness
        self.stream = rng               # private stream: same waste under every strategy
        self.home_composter = False
        self.surge = 1.0
        self.forced_segregation = None
        self.lots = []               # [day, kg, contamination, declared]
        self.last_contamination = 0.0

    # ------------------------------------------------------------ state
    @property
    def stock_kg(self):
        return sum(lot[1] for lot in self.lots)

    @property
    def effective_segregation(self):
        if self.forced_segregation is not None:
            return self.forced_segregation
        return self.segregation

    def oldest_age(self):
        return self.model.day - self.lots[0][0] if self.lots else 0

    def urgency(self):
        return min(1.0, self.oldest_age() / self.profile["max_hold"])

    def is_ready(self):
        """Decide whether to ask for a collection today."""
        if not self.lots:
            return False
        return (
            self.stock_kg >= self.profile["ready_kg"]
            or self.oldest_age() >= self.profile["max_hold"] - 1
        )

    # ------------------------------------------------------------ behaviour
    def produce(self):
        """Dump expired waste, then generate today's waste."""
        ledger = self.model.ledger
        while self.lots and self.oldest_age() > self.profile["max_hold"]:
            kg = self.lots.pop(0)[1]
            ledger.landfill["expired_at_source"] += kg

        self._adapt()

        # Always draw the same random numbers so runs stay comparable.
        noise = self.stream.lognormal(0.0, self.profile["sigma"])
        contam_noise = self.stream.normal(0.0, cfg.CONTAM_NOISE)
        declared_factor = self.stream.uniform(0.75, 1.05)

        weekday = (self.model.day - 1) % 7
        kg = (
            self.profile["base_kg"]
            * cfg.WEEKDAY_FACTORS[self.kind][weekday]
            * noise
            * self.surge
        )
        ledger.generated += kg
        if self.home_composter:
            at_home = kg * cfg.HOME_COMPOST_FRACTION
            ledger.home_composted += at_home
            kg -= at_home

        contamination = float(np.clip(
            cfg.CONTAM_MIN
            + (1.0 - self.effective_segregation) * cfg.CONTAM_SPAN
            + contam_noise,
            0.0, 0.6,
        ))
        self.last_contamination = contamination
        self.lots.append([self.model.day, kg, contamination, contamination * declared_factor])

    def _adapt(self):
        policy = self.model.authority
        push = (
            cfg.AWARENESS_EFFECT * policy.awareness
            + cfg.INCENTIVE_EFFECT * policy.incentive
        ) * self.responsiveness
        self.segregation += push * (1.0 - self.segregation)
        self.segregation += cfg.SEGREGATION_DECAY * (self.base_segregation - self.segregation)

    def receive_feedback(self):
        """A facility rejected this generator's load."""
        self.segregation = min(
            1.0, self.segregation + cfg.FEEDBACK_EFFECT * self.responsiveness
        )

    def hand_over(self, kg):
        """Give up to kg of the oldest stock. Returns (kg, contamination, declared)."""
        taken = contaminant = declared = 0.0
        while self.lots and kg - taken > 1e-9:
            lot = self.lots[0]
            part = min(lot[1], kg - taken)
            taken += part
            contaminant += part * lot[2]
            declared += part * lot[3]
            lot[1] -= part
            if lot[1] <= 1e-9:
                self.lots.pop(0)
        if taken <= 0:
            return 0.0, 0.0, 0.0
        return taken, contaminant / taken, declared / taken
