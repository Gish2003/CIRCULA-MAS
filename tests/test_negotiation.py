from circula.agents import Parcel
from circula.messages import Performative


def facilities(model):
    return model.facilities  # [A: strict, no sorting; B: sorts]


def test_facility_accepts_clean_load_that_fits(model):
    a, _ = facilities(model)
    assert a.quote(50.0, declared=0.05).kind == "accept"


def test_facility_counters_with_partial_quantity(model):
    a, _ = facilities(model)
    quote = a.quote(a.receive_cap + 100.0, declared=0.05)
    assert quote.kind == "partial"
    assert quote.kg == a.free_capacity()


def test_facility_defers_when_receiving_bay_is_full(model):
    a, _ = facilities(model)
    a.received_today = a.receive_cap
    assert a.quote(20.0, declared=0.05).kind == "later"


def test_strict_facility_rejects_but_sorting_facility_counters(model):
    a, b = facilities(model)
    assert a.quote(20.0, declared=0.20).kind == "reject"
    assert b.quote(20.0, declared=0.20).kind == "sort"
    assert b.quote(20.0, declared=0.45).kind == "reject"


def test_offline_or_full_facility_rejects(model):
    a, _ = facilities(model)
    a.online = False
    assert a.quote(20.0, declared=0.05).kind == "reject"
    a.online = True
    a.process_cap = 0.0
    assert a.quote(20.0, declared=0.05).kind == "reject"


def test_sorting_removes_contaminants_to_landfill(model):
    _, b = facilities(model)
    taken, status = b.receive(100.0, contamination=0.20)
    assert (taken, status) == (100.0, "accepted")
    assert model.ledger.landfill["sorting_residue"] > 0
    assert b.pending_contaminant / b.pending_kg < 0.20


def test_gate_rejection_sends_feedback_to_the_source(model):
    a, _ = facilities(model)
    collector, source = model.collectors[0], model.generators[0]
    source.segregation = 0.3
    parcel = Parcel(source, kg=10.0, contamination=0.25, declared=0.10)
    collector.parcels.append(parcel)

    assert model.deliver(collector, parcel, a, parcel.kg) == "contaminated"
    assert parcel.kg == 10.0                      # still on the truck
    assert source.segregation > 0.3
    assert model.bus.today[-1].performative is Performative.INFORM
    assert model.bus.today[-1].receiver == source.name


def test_collector_falls_back_to_second_facility(model):
    a, b = facilities(model)
    a.online = False
    collector, source = model.collectors[0], model.generators[0]
    parcel = Parcel(source, kg=10.0, contamination=0.05, declared=0.05)
    collector.parcels.append(parcel)
    model.contaminated_loads_today = 0

    model.strategy.arrange_deliveries()

    assert collector.parcels == []
    assert b.received_today == 10.0
    assert any(
        m.sender == a.name and m.performative is Performative.REJECT for m in model.bus.today
    )


def test_next_day_booking_is_honoured(model):
    a, b = facilities(model)
    b.online = False
    a.received_today = a.receive_cap
    collector, source = model.collectors[0], model.generators[0]
    parcel = Parcel(source, kg=10.0, contamination=0.05, declared=0.05)
    collector.parcels.append(parcel)

    model.strategy.arrange_deliveries()
    assert parcel.booked is a and a.reserved_kg == 10.0

    a.start_day()
    model._deliver_bookings()
    assert collector.parcels == []
    assert a.reserved_kg == 0.0 and a.received_today == 10.0


def test_low_price_offer_only_accepted_when_stock_builds_up(model):
    a, _ = facilities(model)
    a.inventory_kg = 0.1 * a.storage_cap
    assert not a.accepts_offer(a.price * 0.9)
    a.inventory_kg = 0.4 * a.storage_cap
    assert a.accepts_offer(a.price * 0.9)
    assert not a.accepts_offer(a.price * 0.5)
