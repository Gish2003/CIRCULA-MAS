"""Local authority: weekly policy only, never operational decisions."""

import mesa

from .. import config as cfg
from ..messages import POLICY, Performative


class AuthorityAgent(mesa.Agent):
    def __init__(self, model):
        super().__init__(model)
        self.name = "Local authority"
        self.pos = (10, 10)
        self.awareness = 0          # 0..MAX_AWARENESS
        self.incentive = False
        self._seen_accepted = 0.0
        self._seen_contaminant = 0.0
        self.contaminated_loads = 0
        self.last_contamination = None

    def review(self):
        """Read last week's aggregate indicators and adjust policy."""
        ledger = self.model.ledger
        accepted = ledger.accepted - self._seen_accepted
        contaminant = ledger.accepted_contaminant - self._seen_contaminant
        new_rejects, self.contaminated_loads = self.contaminated_loads, 0
        self._seen_accepted = ledger.accepted
        self._seen_contaminant = ledger.accepted_contaminant
        if accepted <= 0:
            return
        self.last_contamination = contaminant / accepted

        before = (self.awareness, self.incentive)
        too_dirty = self.last_contamination > cfg.CONTAMINATION_TARGET or new_rejects > 0
        if too_dirty:
            if self.awareness < cfg.MAX_AWARENESS:
                self.awareness += 1
            else:
                self.incentive = True
        elif self.last_contamination < 0.8 * cfg.CONTAMINATION_TARGET:
            if self.incentive:
                self.incentive = False
            elif self.awareness > 0:
                self.awareness -= 1

        if (self.awareness, self.incentive) != before:
            self.model.bus.send(
                self, "all generators", Performative.INFORM, POLICY,
                f"contamination {self.last_contamination:.1%}: awareness level "
                f"{self.awareness}, incentive {'on' if self.incentive else 'off'}",
            )

        for facility in self.model.facilities:
            usage = facility.active_kg / facility.process_cap
            if usage > 0.9:
                self.model.bus.send(
                    self, facility, Performative.INFORM, POLICY,
                    f"{facility.name} is overloaded ({usage:.0%} of processing capacity)",
                )
