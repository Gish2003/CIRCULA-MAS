"""Decentralized MAS: every deal is negotiated between the two parties.

This class only carries messages between agents. Each decision is made by the
agent that owns it, from its own state (score_request, quote, facility_cost,
bid, accepts_offer).
"""

from collections import defaultdict

from ..geometry import distance_km
from ..messages import COMPOST, DELIVERY, PICKUP, Performative
from .base import Strategy

USABLE = ("accept", "sort", "partial")


class DecentralizedStrategy(Strategy):
    # ------------------------------------------------------------ pickups
    def match_pickups(self):
        """Contract net: generators request, collectors bid, generators choose."""
        bus = self.model.bus
        open_requests = [g for g in self.model.generators if g.is_ready()]
        for g in open_requests:
            bus.send(
                g, "all collectors", Performative.REQUEST, PICKUP,
                f"{g.stock_kg:.0f} kg ready (urgency {g.urgency():.0%})",
            )

        while open_requests:
            proposals = defaultdict(list)
            for collector in self.model.shuffled(self.model.collectors):
                reachable = [g for g in open_requests if collector.can_reach(g)]
                if not reachable:
                    continue
                target = max(reachable, key=collector.score_request)
                offer = min(target.stock_kg, collector.free_kg)
                proposals[target].append((collector, offer))
                bus.send(
                    collector, target, Performative.PROPOSE, PICKUP,
                    f"can collect {offer:.0f} kg today",
                )
            if not proposals:
                break

            for generator, offers in proposals.items():
                # Generator prefers the offer that takes most, then the nearest.
                offers.sort(key=lambda o: (-o[1], distance_km(o[0].location, generator.pos)))
                winner = offers[0][0]
                bus.send(generator, winner, Performative.ACCEPT, PICKUP, "offer accepted")
                for loser, _ in offers[1:]:
                    bus.send(generator, loser, Performative.REJECT, PICKUP, "chose another collector")
                self.model.pickup(winner, generator, winner.free_kg)
                if generator.stock_kg < 1.0:
                    open_requests.remove(generator)

        for g in open_requests:
            bus.send(g, "all collectors", Performative.INFORM, PICKUP, "no offer today, will wait")

    # ------------------------------------------------------------ deliveries
    def arrange_deliveries(self):
        for collector in self.model.shuffled(self.model.collectors):
            waiting = [p for p in collector.parcels if p.booked is None]
            for parcel in sorted(waiting, key=lambda p: -p.kg):
                self._place(collector, parcel)

    def _place(self, collector, parcel):
        bus = self.model.bus
        tried = set()
        while parcel.kg > 1e-9:
            quotes = []
            for facility in self.model.facilities:
                if facility.name in tried:
                    continue
                bus.send(
                    collector, facility, Performative.REQUEST, DELIVERY,
                    f"{parcel.kg:.0f} kg, declared contamination {parcel.declared:.0%}",
                )
                quote = facility.quote(parcel.kg, parcel.declared)
                self._reply(facility, collector, quote)
                if quote.kind == "reject":
                    collector.remember(facility, 0.0)
                quotes.append((facility, quote))

            usable = [(f, q) for f, q in quotes if q.kind in USABLE]
            if not usable:
                later = [(f, q) for f, q in quotes if q.kind == "later"]
                if later and parcel.nights == 0:
                    facility, quote = min(later, key=lambda x: collector.facility_cost(x[0]))
                    facility.book(parcel.kg)
                    parcel.booked = facility
                    bus.send(
                        collector, facility, Performative.CONFIRM, DELIVERY,
                        f"booked {parcel.kg:.0f} kg for tomorrow",
                    )
                return

            # Prefer a facility that takes the whole load, then the cheapest one.
            facility, quote = min(
                usable,
                key=lambda x: (x[1].kg < parcel.kg - 1e-9, collector.facility_cost(x[0])),
            )
            tried.add(facility.name)
            bus.send(
                collector, facility, Performative.CONFIRM, DELIVERY,
                f"delivering {quote.kg:.0f} kg",
            )
            wanted = quote.kg
            before = parcel.kg
            result = self.model.deliver(collector, parcel, facility, wanted)
            collector.remember(facility, (before - parcel.kg) / before)
            if result in ("contaminated", "offline", "full"):
                bus.send(
                    facility, collector, Performative.REJECT, DELIVERY,
                    f"turned away at the gate: {result}",
                )

    def _reply(self, facility, collector, quote):
        performative = {
            "accept": Performative.ACCEPT,
            "sort": Performative.COUNTER,
            "partial": Performative.COUNTER,
            "later": Performative.COUNTER,
            "reject": Performative.REJECT,
        }[quote.kind]
        text = quote.reason or f"can take all {quote.kg:.0f} kg"
        self.model.bus.send(facility, collector, performative, DELIVERY, text)

    # ------------------------------------------------------------ compost
    def distribute_compost(self):
        bus = self.model.bus
        facilities = self.model.facilities
        buyers = [u for u in self.model.users if u.wants_to_buy()]
        if not buyers:
            return
        for f in facilities:
            if f.inventory_kg >= 1.0:
                bus.send(
                    f, "all users", Performative.PROPOSE, COMPOST,
                    f"{f.inventory_kg:.0f} kg, quality {f.inventory_quality:.0f}, "
                    f"price {f.price:.1f}",
                )

        started_with = {u.name: u.bought_kg for u in buyers}
        refused = defaultdict(set)
        while buyers:
            requests = defaultdict(list)
            for user in list(buyers):
                options = [
                    f for f in facilities if f.name not in refused[user.name] and user.suits(f)
                ]
                if not options or user.need_kg < 1.0:
                    buyers.remove(user)
                    continue
                facility = min(options, key=user.offer_cost)
                price = user.bid(facility)
                if facility.price <= user.wtp:
                    bus.send(
                        user, facility, Performative.REQUEST, COMPOST,
                        f"{user.need_kg:.0f} kg at {price:.1f}",
                    )
                else:
                    price = user.wtp
                    bus.send(
                        user, facility, Performative.COUNTER, COMPOST,
                        f"offers {price:.1f} for {user.need_kg:.0f} kg",
                    )
                    if not facility.accepts_offer(price):
                        bus.send(facility, user, Performative.REJECT, COMPOST, "price too low")
                        refused[user.name].add(facility.name)
                        continue
                requests[facility].append((price, user))

            for facility, bids in requests.items():
                bids.sort(key=lambda b: -b[0])      # highest price first
                for price, user in bids:
                    kg = min(user.need_kg, facility.inventory_kg)
                    refused[user.name].add(facility.name)
                    if kg < 1.0:
                        bus.send(facility, user, Performative.REJECT, COMPOST, "sold out")
                        continue
                    reply = Performative.ACCEPT if kg >= user.need_kg - 1e-9 else Performative.COUNTER
                    bus.send(facility, user, reply, COMPOST, f"{kg:.0f} kg at {price:.1f}")
                    bus.send(user, facility, Performative.CONFIRM, COMPOST, f"takes {kg:.0f} kg")
                    self.model.sell(facility, user, kg)

        for user in self.model.users:
            if user.name in started_with and user.bought_kg == started_with[user.name]:
                user.had_shortfall()
