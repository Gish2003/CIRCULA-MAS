"""Material accounting. Every kilogram must be somewhere."""

from collections import defaultdict
from dataclasses import dataclass, field


class MassBalanceError(AssertionError):
    pass


@dataclass
class Ledger:
    # waste side
    generated: float = 0.0
    home_composted: float = 0.0
    collected: float = 0.0
    accepted: float = 0.0                 # feedstock that entered composting
    accepted_contaminant: float = 0.0     # kg of contaminants inside it
    landfill: dict = field(default_factory=lambda: defaultdict(float))
    # composting side
    initial_feedstock: float = 0.0        # batches already in progress on day 0
    initial_compost: float = 0.0
    compost_produced: float = 0.0
    process_loss: float = 0.0
    sold: float = 0.0
    overflow: float = 0.0                 # finished compost with nowhere to store
    demanded: float = 0.0
    # money
    transport_cost: float = 0.0
    processing_cost: float = 0.0

    @property
    def total_landfill(self):
        return sum(self.landfill.values())

    def check(self, model, tolerance=1e-6):
        at_source = sum(g.stock_kg for g in model.generators)
        in_vehicles = sum(c.load_kg for c in model.collectors)
        in_batches = sum(f.in_process_kg for f in model.facilities)
        inventory = sum(f.inventory_kg for f in model.facilities)
        balances = {
            "waste": (
                self.generated,
                self.home_composted + at_source + in_vehicles
                + self.total_landfill + self.accepted,
            ),
            "feedstock": (
                self.initial_feedstock + self.accepted,
                in_batches + self.compost_produced + self.process_loss,
            ),
            "compost": (
                self.initial_compost + self.compost_produced,
                inventory + self.sold + self.overflow,
            ),
        }
        for name, (inflow, accounted) in balances.items():
            if abs(inflow - accounted) > tolerance * max(1.0, inflow):
                raise MassBalanceError(
                    f"day {model.day}: {name} balance broken "
                    f"({inflow:.4f} kg in, {accounted:.4f} kg accounted)"
                )
