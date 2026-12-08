import pytest

from circula import STRATEGIES, CirculaModel
from circula.config import AGENT_COUNTS

SMALLEST = {name: low for name, (_, low, _) in AGENT_COUNTS.items()}
LARGEST = {name: high for name, (_, _, high) in AGENT_COUNTS.items()}


@pytest.mark.parametrize("counts", [SMALLEST, LARGEST], ids=["smallest", "largest"])
@pytest.mark.parametrize("strategy", STRATEGIES)
def test_extreme_community_sizes_run(strategy, counts):
    # outage takes Facility A offline, the hardest case with a single facility
    model = CirculaModel(strategy=strategy, scenario_name="outage", seed=2, **counts)
    model.run()   # the ledger is checked every day
    assert model.day == 150
    assert len(model.generators) == (
        counts["n_households"] + counts["n_restaurants"] + counts["n_markets"]
    )
    assert len(model.collectors) == counts["n_collectors"]
    assert len(model.facilities) == counts["n_facilities"]
    assert len(model.users) == counts["n_users"]


def test_no_two_agents_share_a_site():
    model = CirculaModel(**LARGEST)
    sites = [
        a.depot if hasattr(a, "depot") else a.pos
        for a in [*model.generators, *model.collectors, *model.facilities, *model.users]
    ]
    assert len(sites) == len(set(sites))
    names = [u.name for u in model.users]
    assert len(names) == len(set(names))


def test_count_outside_limits_is_refused():
    with pytest.raises(ValueError):
        CirculaModel(n_collectors=0)
