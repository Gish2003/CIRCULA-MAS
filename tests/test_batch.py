from circula.batch import CompostBatch, Stage


def test_batch_moves_through_stages():
    batch = CompostBatch("A", 1, 100.0, 0.10, maturity_days=100)
    stages = []
    for _ in range(100):
        stages.append(batch.stage)
        batch.advance()
    assert stages[0] is Stage.ACTIVE
    assert stages[34] is Stage.ACTIVE and stages[35] is Stage.MATURING
    assert stages[99] is Stage.MATURING
    assert batch.stage is Stage.FINISHED


def test_compost_output_and_quality():
    batch = CompostBatch("A", 1, 100.0, 0.10, maturity_days=90)
    assert round(batch.compost_kg(), 2) == 36.0   # 100 * 0.9 * 0.4
    assert round(batch.quality(), 2) == 80.0


def test_facility_releases_batch_exactly_at_maturity(model):
    facility = model.facilities[0]
    facility.batches.clear()
    model.ledger.initial_feedstock = 0.0
    facility.receive(100.0, contamination=0.05)
    stock = facility.inventory_kg
    for _ in range(facility.maturity_days - 1):
        facility.process()
    assert facility.inventory_kg == stock and len(facility.batches) == 1
    facility.process()
    assert facility.batches == []
    assert facility.inventory_kg > stock
