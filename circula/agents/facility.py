"""Composting facility: finite receiving, processing and storage capacity."""

from dataclasses import dataclass

import mesa

from .. import config as cfg
from ..batch import CompostBatch, Stage


@dataclass
class Quote:
    """A facility's answer to a delivery request."""

    kind: str          # accept | sort | partial | later | reject
    kg: float = 0.0
    reason: str = ""


class FacilityAgent(mesa.Agent):
    def __init__(self, model, spec, capacity_multiplier):
        super().__init__(model)
        self.name = spec["name"]
        self.pos = spec["pos"]
        self.receive_cap = spec["receive_cap"] * capacity_multiplier
        self.process_cap = spec["process_cap"] * capacity_multiplier
        self.storage_cap = spec["storage_cap"] * capacity_multiplier
        self.contam_limit = spec["contam_limit"]
        self.can_sort = spec["can_sort"]
        self.maturity_days = spec["maturity_days"]
        self.process_cost = spec["process_cost"]
        self.online = True
        self.received_today = 0.0
        self.reserved_kg = 0.0       # promised to booked deliveries
        self.pending_kg = 0.0        # today's accepted feedstock, not yet batched
        self.pending_contaminant = 0.0
        self.inventory_kg = 0.0
        self.inventory_quality = 0.0
        self.batches = []
        self._fill_initial(spec, min(1.0, capacity_multiplier))

    def _fill_initial(self, spec, scale):
        """Warm start: the facility was already operating before day 0."""
        intake = spec["initial_intake"] * scale
        for age in range(1, self.maturity_days):
            batch = CompostBatch(
                self.name, -age, intake, cfg.INITIAL_CONTAM, self.maturity_days, age
            )
            self.batches.append(batch)
            self.model.ledger.initial_feedstock += intake
        stock = min(spec["initial_inventory"] * scale, self.storage_cap)
        self.inventory_kg = stock
        self.inventory_quality = 100.0 * (1.0 - cfg.QUALITY_PENALTY * cfg.INITIAL_CONTAM)
        self.model.ledger.initial_compost += stock

    # ------------------------------------------------------------ capacity
    @property
    def active_kg(self):
        return self.pending_kg + sum(
            b.feedstock_kg for b in self.batches if b.stage is Stage.ACTIVE
        )

    @property
    def maturing_kg(self):
        return sum(b.feedstock_kg for b in self.batches if b.stage is Stage.MATURING)

    @property
    def in_process_kg(self):
        return self.pending_kg + sum(b.feedstock_kg for b in self.batches)

    @property
    def storage_fill(self):
        return self.inventory_kg / self.storage_cap if self.storage_cap else 1.0

    @property
    def effective_receive_cap(self):
        if self.storage_fill > cfg.STORAGE_PRESSURE:
            return self.receive_cap * 0.5     # back-pressure from unsold compost
        return self.receive_cap

    def process_room(self):
        return max(0.0, self.process_cap - self.active_kg - self.reserved_kg)

    def free_capacity(self):
        receiving = self.effective_receive_cap - self.received_today - self.reserved_kg
        return max(0.0, min(receiving, self.process_room()))

    # ------------------------------------------------------------ negotiation
    def quote(self, kg, declared):
        """Answer a delivery request using own state and the declared quality."""
        if not self.online:
            return Quote("reject", reason="facility offline")
        if declared > self.contam_limit:
            return Quote("reject", reason=f"contamination {declared:.0%} too high")
        free = self.free_capacity()
        if free >= kg - 1e-9:
            if self.can_sort and declared > cfg.SORT_TRIGGER:
                return Quote("sort", kg, "will accept after sorting")
            return Quote("accept", kg)
        if free >= 1.0:
            return Quote("partial", free, f"only {free:.0f} kg of room today")
        if self.process_room() >= 1.0:
            return Quote("later", min(kg, self.process_room()), "receiving bay full, deliver tomorrow")
        return Quote("reject", reason="processing area full")

    def book(self, kg):
        self.reserved_kg += kg

    # ------------------------------------------------------------ physical gate
    def receive(self, kg, contamination, booked=False):
        """Inspect and take in a load. Returns (kg taken from truck, status)."""
        if booked:
            self.reserved_kg = max(0.0, self.reserved_kg - kg)
        if not self.online:
            return 0.0, "offline"
        if contamination > self.contam_limit:
            return 0.0, "contaminated"
        take = min(kg, self.free_capacity())
        if take <= 1e-9:
            return 0.0, "full"

        ledger = self.model.ledger
        contaminant = take * contamination
        accepted = take
        if self.can_sort and contamination > cfg.SORT_TRIGGER:
            removed = contaminant * cfg.SORT_EFFICIENCY
            contaminant -= removed
            accepted -= removed
            ledger.landfill["sorting_residue"] += removed
            ledger.processing_cost += take * cfg.SORT_COST

        self.received_today += take
        self.pending_kg += accepted
        self.pending_contaminant += contaminant
        ledger.accepted += accepted
        ledger.accepted_contaminant += contaminant
        ledger.processing_cost += accepted * self.process_cost
        return take, "accepted" if take >= kg - 1e-9 else "partial"

    # ------------------------------------------------------------ processing
    def start_day(self):
        self.received_today = 0.0

    def process(self):
        """Form today's batch, age all batches, store finished compost."""
        if self.pending_kg > 1e-9:
            self.batches.append(CompostBatch(
                self.name, self.model.day, self.pending_kg,
                self.pending_contaminant / self.pending_kg, self.maturity_days,
            ))
            self.pending_kg = self.pending_contaminant = 0.0

        ledger = self.model.ledger
        remaining = []
        for batch in self.batches:
            batch.advance()
            if batch.stage is not Stage.FINISHED:
                remaining.append(batch)
                continue
            produced = batch.compost_kg()
            ledger.compost_produced += produced
            ledger.process_loss += batch.feedstock_kg - produced
            stored = min(produced, max(0.0, self.storage_cap - self.inventory_kg))
            ledger.overflow += produced - stored
            if stored > 0:
                total = self.inventory_kg + stored
                self.inventory_quality = (
                    self.inventory_quality * self.inventory_kg + batch.quality() * stored
                ) / total
                self.inventory_kg = total
        self.batches = remaining

    # ------------------------------------------------------------ market
    @property
    def price(self):
        """Posted price falls as unsold compost builds up."""
        glut = max(0.0, self.storage_fill - 0.5) / 0.5
        return cfg.BASE_PRICE * (1.0 - cfg.PRICE_DISCOUNT * min(1.0, glut))

    def accepts_offer(self, offer_price):
        """Take a below-list offer only when stock is building up."""
        return offer_price >= self.price * cfg.PRICE_FLOOR_RATIO and self.storage_fill > 0.25

    def release(self, kg):
        kg = min(kg, self.inventory_kg)
        self.inventory_kg -= kg
        return kg
