"""One coordinator assigns everything using system-wide information.

To keep the comparison fair it only sees DECLARED contamination before delivery,
and its view of facility capacity and outages is one day old.
"""

from ..geometry import distance_km
from ..messages import COMPOST, DELIVERY, PICKUP, Performative
from .base import Strategy

COORDINATOR = "Coordinator"


class CentralizedStrategy(Strategy):
    def __init__(self, model):
        super().__init__(model)
        self.report = {}
        self.end_day()

    def end_day(self):
        """Facilities report their status; the coordinator uses it tomorrow."""
        self.report = {
            f.name: (f.online, min(f.effective_receive_cap, f.process_room()))
            for f in self.model.facilities
        }

    def match_pickups(self):
        ready = [g for g in self.model.generators if g.is_ready()]
        ready.sort(key=lambda g: (-g.urgency(), -g.stock_kg))
        for generator in ready:
            options = [c for c in self.model.collectors if c.can_reach(generator)]
            options.sort(key=lambda c: distance_km(c.location, generator.pos))
            for collector in options:
                if generator.stock_kg < 1.0:
                    break
                kg = self.model.pickup(collector, generator, collector.free_kg)
                self.model.bus.send(
                    COORDINATOR, collector, Performative.INFORM, PICKUP,
                    f"assigned {kg:.0f} kg from {generator.name}",
                )

    def arrange_deliveries(self):
        planned = {f.name: 0.0 for f in self.model.facilities}
        jobs = [(c, p) for c in self.model.collectors for p in c.parcels]
        jobs.sort(key=lambda job: -job[1].kg)
        for collector, parcel in jobs:
            tried = set()
            while parcel.kg > 1e-9:
                facility = self._choose(collector, parcel, planned, tried)
                if facility is None:
                    break
                tried.add(facility.name)
                planned[facility.name] += parcel.kg
                before = parcel.kg
                result = self.model.deliver(collector, parcel, facility, parcel.kg)
                self.model.bus.send(
                    COORDINATOR, collector, Performative.INFORM, DELIVERY,
                    f"deliver {before:.0f} kg to {facility.name}: {result}",
                )

    def _choose(self, collector, parcel, planned, tried):
        """Nearest facility that fits the whole load, else the one with most room."""
        options = []
        for f in self.model.facilities:
            online, room = self.report[f.name]
            room -= planned[f.name]
            if f.name not in tried and online and room >= 1.0 and parcel.declared <= f.contam_limit:
                options.append((f, room))
        if not options:
            return None
        fitting = [f for f, room in options if room >= parcel.kg]
        if fitting:
            return min(fitting, key=lambda f: distance_km(collector.location, f.pos))
        return max(options, key=lambda option: option[1])[0]

    def distribute_compost(self):
        for user in sorted(self.model.users, key=lambda u: -u.need_kg):
            if not user.wants_to_buy():
                continue
            options = [
                f for f in self.model.facilities if user.suits(f) and f.price <= user.wtp
            ]
            options.sort(key=lambda f: -f.inventory_kg)
            for facility in options:
                if user.need_kg < 1.0:
                    break
                kg = self.model.sell(facility, user, user.need_kg)
                self.model.bus.send(
                    COORDINATOR, user, Performative.INFORM, COMPOST,
                    f"allocated {kg:.0f} kg from {facility.name}",
                )
