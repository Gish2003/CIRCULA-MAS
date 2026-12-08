"""Collection vehicle / operator."""

from dataclasses import dataclass

import mesa

from .. import config as cfg
from ..geometry import distance_km


@dataclass
class Parcel:
    """One generator's waste, kept in its own bin on the truck."""

    source: object
    kg: float
    contamination: float
    declared: float
    nights: int = 0
    booked: object = None   # facility that agreed to take it tomorrow
    warned: bool = False    # source already told about contamination


class CollectorAgent(mesa.Agent):
    def __init__(self, model, name, depot, capacity_kg):
        super().__init__(model)
        self.name = name
        self.depot = depot
        self.pos = depot
        self.capacity_kg = capacity_kg
        self.parcels = []
        self.km_today = 0.0
        self.route = [depot]
        self.memory = {}        # facility name -> share of requests accepted

    @property
    def load_kg(self):
        return sum(p.kg for p in self.parcels)

    @property
    def free_kg(self):
        return max(0.0, self.capacity_kg - self.load_kg)

    @property
    def location(self):
        return self.route[-1]

    def start_day(self):
        self.km_today = 0.0
        self.route = [self.depot]

    def drive_to(self, pos):
        if pos != self.location:
            km = distance_km(self.location, pos)
            self.km_today += km
            self.model.ledger.transport_cost += km * cfg.COST_PER_KM
            self.route.append(pos)

    def can_reach(self, generator):
        """Is there room and enough distance budget to serve this pickup?"""
        if self.free_kg < 1.0:
            return False
        to_facility = min(distance_km(generator.pos, f.pos) for f in self.model.facilities)
        needed = distance_km(self.location, generator.pos) + to_facility
        return self.km_today + needed <= cfg.KM_BUDGET

    def score_request(self, generator):
        """Local preference: much waste, close by, urgent."""
        dist = distance_km(self.location, generator.pos)
        return generator.stock_kg / (dist + 1.0) * (1.0 + generator.urgency())

    def facility_cost(self, facility):
        """Lower is better: distance, discounted by past acceptance."""
        memory = self.memory.get(facility.name, 0.5)
        return distance_km(self.location, facility.pos) - cfg.MEMORY_WEIGHT_KM * memory

    def remember(self, facility, accepted_share):
        old = self.memory.get(facility.name, 0.5)
        self.memory[facility.name] = old + cfg.MEMORY_RATE * (accepted_share - old)

    def end_day(self):
        """Return to depot; loads that have waited too long are dumped."""
        self.drive_to(self.depot)
        kept = []
        for parcel in self.parcels:
            parcel.nights += 1
            if parcel.nights > cfg.MAX_VEHICLE_DAYS:
                self.model.ledger.landfill["not_placed"] += parcel.kg
            elif parcel.kg > 1e-9:
                kept.append(parcel)
        self.parcels = kept
