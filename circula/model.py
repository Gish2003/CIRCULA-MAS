"""CirculaModel: the community and its daily cycle."""

from collections import deque

import mesa
import numpy as np

from . import config as cfg
from .agents import (
    AuthorityAgent,
    CollectorAgent,
    CompostUserAgent,
    FacilityAgent,
    GeneratorAgent,
    Parcel,
)
from .events import apply_events
from .ledger import Ledger
from .messages import DELIVERY, MessageBus, Performative
from .metrics import MODEL_REPORTERS
from .strategies import STRATEGY_CLASSES


class CirculaModel(mesa.Model):
    # The parameter is called scenario_name because mesa.Model already uses
    # "scenario" for its own experiment objects.
    def __init__(
        self,
        strategy="decentralized",
        scenario_name="normal",
        seed=42,
        segregation_level=0.75,
        collector_capacity=300.0,
        capacity_multiplier=1.0,
        demand_multiplier=1.0,
        home_compost_share=0.0,
        days=150,
        n_households=15,
        n_restaurants=5,
        n_markets=3,
        n_collectors=3,
        n_facilities=2,
        n_users=5,
    ):
        super().__init__(rng=int(seed))
        self.config = cfg.SimConfig(
            strategy=strategy,
            scenario=scenario_name,
            seed=int(seed),
            days=int(days),
            segregation_level=segregation_level,
            collector_capacity=collector_capacity,
            capacity_multiplier=capacity_multiplier,
            demand_multiplier=demand_multiplier,
            home_compost_share=home_compost_share,
            n_households=n_households,
            n_restaurants=n_restaurants,
            n_markets=n_markets,
            n_collectors=n_collectors,
            n_facilities=n_facilities,
            n_users=n_users,
        )
        self.day = 0
        self.contaminated_loads_today = 0
        self.ledger = Ledger()
        self.bus = MessageBus()
        self.recent_flows = deque(maxlen=7)

        # Independent random streams, so that the community and the waste it
        # produces are identical under every coordination strategy.
        layout_seq, order_seq, gen_seq, user_seq = np.random.SeedSequence(int(seed)).spawn(4)
        layout = np.random.default_rng(layout_seq)
        self.order_rng = np.random.default_rng(order_seq)

        self.authority = AuthorityAgent(self)
        self.facilities = [
            FacilityAgent(self, spec, capacity_multiplier)
            for spec in cfg.FACILITY_SPECS[:self.config.n_facilities]
        ]
        self.collectors = [
            CollectorAgent(self, f"Collector {i + 1}", depot, collector_capacity)
            for i, depot in enumerate(cfg.COLLECTOR_DEPOTS[:self.config.n_collectors])
        ]
        specs = cfg.user_specs(self.config.n_users)
        self.users = [
            CompostUserAgent(self, spec, np.random.default_rng(seq))
            for spec, seq in zip(specs, user_seq.spawn(len(specs)))
        ]
        self.generators = self._create_generators(layout, gen_seq)
        self._separate_sites()

        households = [g for g in self.generators if g.kind == "household"]
        self.household_order = [households[i] for i in layout.permutation(len(households))]
        self.set_home_composting(home_compost_share)
        self.spike_generators = self._pick_spike_generators(layout)

        self.strategy = STRATEGY_CLASSES[strategy](self)
        self.datacollector = mesa.DataCollector(model_reporters=MODEL_REPORTERS)
        self.datacollector.collect(self)

    # ------------------------------------------------------------ setup
    def _create_generators(self, layout, gen_seq):
        # Only the default sites are reserved, so that changing the number of
        # facilities, collectors or users never moves the generators.
        used = {spec["pos"] for spec in cfg.FACILITY_SPECS[:2]}
        used |= set(cfg.COLLECTOR_DEPOTS[:3])
        used |= {spec["pos"] for spec in cfg.USER_SPECS}
        areas = {"household": (0, 20), "restaurant": (5, 16), "market": (6, 15)}
        counts = {
            "household": self.config.n_households,
            "restaurant": self.config.n_restaurants,
            "market": self.config.n_markets,
        }
        total = sum(counts.values())
        streams = iter(gen_seq.spawn(total))
        generators = []
        for kind, count in counts.items():
            low, high = areas[kind]
            for number in range(1, count + 1):
                pos = None
                while pos is None or pos in used:
                    pos = (int(layout.integers(low, high)), int(layout.integers(low, high)))
                used.add(pos)
                spread = layout.uniform(-cfg.SEGREGATION_SPREAD, cfg.SEGREGATION_SPREAD)
                generators.append(GeneratorAgent(
                    self,
                    name=f"{kind.title()} {number}",
                    kind=kind,
                    pos=pos,
                    segregation=float(np.clip(self.config.segregation_level + spread, 0.0, 1.0)),
                    responsiveness=float(layout.uniform(0.3, 1.0)),
                    rng=np.random.default_rng(next(streams)),
                ))
        return generators

    def _separate_sites(self):
        """Move added facilities, depots and users off occupied cells."""
        taken = {g.pos for g in self.generators}
        for agent in [*self.facilities, *self.collectors, *self.users]:
            pos = agent.pos
            if pos in taken:
                cells = (
                    (x, y) for x in range(cfg.GRID_SIZE) for y in range(cfg.GRID_SIZE)
                    if (x, y) not in taken
                )
                pos = min(cells, key=lambda c: abs(c[0] - agent.pos[0]) + abs(c[1] - agent.pos[1]))
                agent.pos = pos
                if agent in self.collectors:
                    agent.depot, agent.route = pos, [pos]
            taken.add(pos)

    def _pick_spike_generators(self, layout):
        chosen = []
        # the same proportion of each kind whatever the community size
        for kind, share in (("household", 1 / 3), ("restaurant", 0.4), ("market", 2 / 3)):
            pool = [g for g in self.generators if g.kind == kind]
            count = round(share * len(pool))
            chosen += [pool[i] for i in layout.permutation(len(pool))[:count]]
        return chosen

    def set_home_composting(self, share):
        count = round(share * len(self.household_order))
        for index, household in enumerate(self.household_order):
            household.home_composter = index < count

    # ------------------------------------------------------------ physical actions
    # All strategies use these, so they all obey the same limits.
    def shuffled(self, items):
        return [items[i] for i in self.order_rng.permutation(len(items))]

    def pickup(self, collector, generator, max_kg):
        collector.drive_to(generator.pos)
        kg, contamination, declared = generator.hand_over(min(max_kg, collector.free_kg))
        if kg > 0:
            collector.parcels.append(Parcel(generator, kg, contamination, declared))
            self.ledger.collected += kg
        return kg

    def deliver(self, collector, parcel, facility, kg):
        booked = parcel.booked is facility
        parcel.booked = None
        collector.drive_to(facility.pos)
        taken, status = facility.receive(min(kg, parcel.kg), parcel.contamination, booked)
        parcel.kg -= taken
        if status == "contaminated":
            self.warn_generator(facility, parcel)
        if parcel.kg <= 1e-9:
            collector.parcels.remove(parcel)
        return status

    def discard(self, collector, parcel, reason):
        self.ledger.landfill[f"rejected_{reason}"] += parcel.kg
        parcel.kg = 0.0
        collector.parcels.remove(parcel)

    def warn_generator(self, sender, parcel):
        """Contamination feedback to the source, once per load."""
        if parcel.warned:
            return
        parcel.warned = True
        self.contaminated_loads_today += 1
        parcel.source.receive_feedback()
        self.bus.send(
            sender, parcel.source, Performative.INFORM, DELIVERY,
            f"load refused: contamination {parcel.contamination:.0%}, please separate better",
        )

    def sell(self, facility, user, kg):
        kg = facility.release(min(kg, user.need_kg))
        user.need_kg -= kg
        user.bought_kg += kg
        self.ledger.sold += kg
        return kg

    def _deliver_bookings(self):
        for collector in self.collectors:
            for parcel in list(collector.parcels):
                if parcel.booked is not None:
                    self.deliver(collector, parcel, parcel.booked, parcel.kg)

    def _warn_unplaceable(self):
        """Loads no facility would take, judging by their declared quality."""
        highest = max(f.contam_limit for f in self.facilities)
        for collector in self.collectors:
            for parcel in collector.parcels:
                if parcel.declared > highest:
                    self.warn_generator(collector, parcel)

    # ------------------------------------------------------------ daily cycle
    def step(self):
        self.day += 1
        self.bus.new_day(self.day)
        self.contaminated_loads_today = 0
        accepted_before = self.ledger.accepted
        landfill_before = self.ledger.total_landfill

        apply_events(self)
        for facility in self.facilities:
            facility.start_day()
        for collector in self.collectors:
            collector.start_day()
        if self.day > 1 and self.day % cfg.AUTHORITY_PERIOD == 1:
            self.authority.review()

        for generator in self.generators:
            generator.produce()
        self.strategy.match_pickups()
        self._deliver_bookings()
        self.strategy.arrange_deliveries()
        self._warn_unplaceable()
        for collector in self.collectors:
            collector.end_day()
        for facility in self.facilities:
            facility.process()
        for user in self.users:
            user.update_demand()
        self.strategy.distribute_compost()
        self.strategy.end_day()

        self.authority.contaminated_loads += self.contaminated_loads_today
        self.recent_flows.append((
            self.ledger.accepted - accepted_before,
            self.ledger.total_landfill - landfill_before,
        ))
        self.ledger.check(self)
        self.datacollector.collect(self)
        if self.day >= self.config.days:
            self.running = False

    def run(self):
        while self.running:
            self.step()
        return self.datacollector.get_model_vars_dataframe()
