import pytest

from circula import SCENARIOS, STRATEGIES, CirculaModel
from circula.ledger import MassBalanceError


@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("strategy", STRATEGIES)
def test_every_kilogram_is_accounted_for(strategy, scenario):
    # model.step() checks the ledger every day and raises if anything is lost.
    model = CirculaModel(strategy=strategy, scenario_name=scenario, seed=3)
    model.run()
    assert model.day == 150
    assert model.ledger.accepted > 0
    assert model.ledger.sold > 0


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_capacity_limits_are_never_exceeded(strategy):
    model = CirculaModel(strategy=strategy, scenario_name="surge", seed=5)
    while model.running:
        model.step()
        for collector in model.collectors:
            assert collector.load_kg <= collector.capacity_kg + 1e-6
        for facility in model.facilities:
            assert facility.received_today <= facility.receive_cap + 1e-6
            assert facility.inventory_kg <= facility.storage_cap + 1e-6
            assert facility.active_kg <= facility.process_cap + 1e-6


def test_the_ledger_check_detects_lost_material(model):
    model.step()
    model.ledger.generated += 5.0
    with pytest.raises(MassBalanceError):
        model.ledger.check(model)
