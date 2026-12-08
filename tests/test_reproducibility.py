import pandas as pd
import pytest

from circula import SCENARIOS, STRATEGIES, CirculaModel


def test_same_seed_gives_identical_run():
    first = CirculaModel(seed=11, days=60).run()
    second = CirculaModel(seed=11, days=60).run()
    pd.testing.assert_frame_equal(first, second)


def test_different_seed_gives_different_run():
    first = CirculaModel(seed=11, days=30).run()
    second = CirculaModel(seed=12, days=30).run()
    assert not first.equals(second)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_all_strategies_face_the_same_waste_and_demand(scenario):
    totals = []
    for strategy in STRATEGIES:
        model = CirculaModel(strategy=strategy, scenario_name=scenario, seed=4)
        model.run()
        totals.append((model.ledger.generated, model.ledger.demanded))
    assert totals[1] == pytest.approx(totals[0])
    assert totals[2] == pytest.approx(totals[0])
