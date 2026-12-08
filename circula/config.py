"""All model parameters.

Every number here is a SYNTHETIC SIMULATION ASSUMPTION unless docs/assumptions.md
says otherwise. Change values here, not inside the agent code.
"""

from dataclasses import dataclass

STRATEGIES = ("fixed", "centralized", "decentralized")
SCENARIOS = (
    "normal",
    "surge",
    "contamination",
    "outage",
    "demand_drop",
    "home_composting",
)

SCENARIO_LABELS = {
    "normal": "S1 Normal operations",
    "surge": "S2 Waste surge",
    "contamination": "S3 Contamination spike",
    "outage": "S4 Facility A outage",
    "demand_drop": "S5 Compost demand drop",
    "home_composting": "S6 Home composting",
}

# (first day, last day) of each disruption; None means "until the end".
EVENT_WINDOWS = {
    "surge": (60, 69),
    "contamination": (50, 70),
    "outage": (40, 55),
    "demand_drop": (60, 89),
    "home_composting": (30, None),
}


# Adjustable agent counts: name -> (default, minimum, maximum).
# There is always exactly one local authority.
AGENT_COUNTS = {
    "n_households": (15, 1, 60),
    "n_restaurants": (5, 0, 20),
    "n_markets": (3, 0, 10),
    "n_collectors": (3, 1, 10),
    "n_facilities": (2, 1, 4),
    "n_users": (5, 1, 15),
}


@dataclass
class SimConfig:
    """Run-level settings (these are the dashboard sliders)."""

    strategy: str = "decentralized"
    scenario: str = "normal"
    seed: int = 42
    days: int = 150
    segregation_level: float = 0.75   # mean source-segregation quality, 0..1
    collector_capacity: float = 300.0  # kg per vehicle
    capacity_multiplier: float = 1.0   # scales all facility capacities
    demand_multiplier: float = 1.0
    home_compost_share: float = 0.0    # share of households composting at home
    n_households: int = AGENT_COUNTS["n_households"][0]
    n_restaurants: int = AGENT_COUNTS["n_restaurants"][0]
    n_markets: int = AGENT_COUNTS["n_markets"][0]
    n_collectors: int = AGENT_COUNTS["n_collectors"][0]
    n_facilities: int = AGENT_COUNTS["n_facilities"][0]
    n_users: int = AGENT_COUNTS["n_users"][0]

    def __post_init__(self):
        if self.strategy not in STRATEGIES:
            raise ValueError(f"unknown strategy: {self.strategy}")
        if self.scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario: {self.scenario}")
        for name, (_, low, high) in AGENT_COUNTS.items():
            value = int(getattr(self, name))
            if not low <= value <= high:
                raise ValueError(f"{name} must be between {low} and {high}, got {value}")
            setattr(self, name, value)


# ---------------------------------------------------------------- community map
GRID_SIZE = 20          # cells
CELL_KM = 0.5
ROAD_FACTOR = 1.3       # road distance / straight grid distance

# ---------------------------------------------------------------- generators
GENERATOR_PROFILES = {
    # base_kg: mean daily organic waste, sigma: log-normal spread,
    # ready_kg: stock that triggers a collection request,
    # max_hold: days waste can wait before it is dumped
    "household": dict(base_kg=1.5, sigma=0.30, ready_kg=3.0, max_hold=4),
    "restaurant": dict(base_kg=18.0, sigma=0.30, ready_kg=10.0, max_hold=2),
    "market": dict(base_kg=90.0, sigma=0.35, ready_kg=30.0, max_hold=2),
}

# Monday .. Sunday activity multipliers
WEEKDAY_FACTORS = {
    "household": (1.0, 1.0, 1.0, 1.0, 1.0, 1.2, 1.2),
    "restaurant": (0.9, 0.9, 1.0, 1.0, 1.2, 1.3, 1.2),
    "market": (0.9, 0.9, 1.2, 0.9, 1.0, 1.4, 1.3),
}

CONTAM_MIN = 0.02
CONTAM_SPAN = 0.33      # contamination = CONTAM_MIN + (1 - s) * CONTAM_SPAN + noise
CONTAM_NOISE = 0.015
SEGREGATION_SPREAD = 0.20
SEGREGATION_DECAY = 0.01     # daily pull back towards the generator's habit
AWARENESS_EFFECT = 0.002     # per awareness level per day
INCENTIVE_EFFECT = 0.003     # per day while the incentive is on
FEEDBACK_EFFECT = 0.05       # one-off gain after a rejected load

HOME_COMPOST_FRACTION = 0.6  # of an adopting household's waste
SCENARIO_HOME_SHARE = 0.4    # S6 adoption share

SURGE_FACTOR = 3.0
CONTAMINATION_SPIKE_S = 0.10
DEMAND_DROP_FACTOR = 0.3

# ---------------------------------------------------------------- collectors
# one per possible collector; the first n_collectors are used
COLLECTOR_DEPOTS = (
    (4, 4), (10, 16), (15, 9), (12, 3), (2, 2),
    (18, 18), (6, 18), (1, 13), (19, 7), (9, 1),
)
KM_BUDGET = 60.0             # per vehicle per day
COST_PER_KM = 100.0          # LKR
MAX_VEHICLE_DAYS = 1         # a load may stay in the truck one night
MEMORY_RATE = 0.2            # acceptance-memory smoothing
MEMORY_WEIGHT_KM = 8.0       # how many km a perfect acceptance record is worth

# ---------------------------------------------------------------- facilities
FACILITY_SPECS = (
    dict(
        name="Facility A", pos=(8, 11),
        receive_cap=200.0, process_cap=6000.0, storage_cap=1500.0,
        contam_limit=0.12, can_sort=False, maturity_days=90,
        process_cost=4.0, initial_intake=130.0, initial_inventory=400.0,
    ),
    dict(
        name="Facility B", pos=(17, 3),
        receive_cap=350.0, process_cap=15000.0, storage_cap=3000.0,
        contam_limit=0.30, can_sort=True, maturity_days=120,
        process_cost=5.0, initial_intake=230.0, initial_inventory=700.0,
    ),
    # C and D exist only when n_facilities is raised above 2
    dict(
        name="Facility C", pos=(4, 14),
        receive_cap=150.0, process_cap=5000.0, storage_cap=1200.0,
        contam_limit=0.15, can_sort=False, maturity_days=100,
        process_cost=4.5, initial_intake=90.0, initial_inventory=300.0,
    ),
    dict(
        name="Facility D", pos=(15, 17),
        receive_cap=200.0, process_cap=8000.0, storage_cap=2000.0,
        contam_limit=0.25, can_sort=True, maturity_days=110,
        process_cost=5.5, initial_intake=120.0, initial_inventory=400.0,
    ),
)
SORT_TRIGGER = 0.10      # a sorting facility sorts loads above this contamination
SORT_EFFICIENCY = 0.70   # share of contaminants removed by sorting
SORT_COST = 3.0          # LKR per kg sorted
STORAGE_PRESSURE = 0.85  # above this fill level receiving capacity is halved
ACTIVE_SHARE = 0.35      # share of maturity time spent in active composting
COMPOST_YIELD = 0.40
QUALITY_PENALTY = 2.0    # quality = 100 * (1 - QUALITY_PENALTY * contamination)
INITIAL_CONTAM = 0.09

# ---------------------------------------------------------------- compost market
BASE_PRICE = 20.0        # LKR per kg
PRICE_DISCOUNT = 0.40    # maximum discount when storage is full
PRICE_FLOOR_RATIO = 0.80 # lowest counter-offer a facility will take
MIN_ORDER_KG = 20.0
NEED_CAP_DAYS = 7        # users do not carry more than a week of unmet need
TRANSPORT_PER_KM = 0.15  # LKR per kg per km, used by users to compare offers

USER_SPECS = (
    dict(name="Paddy farmer", pos=(2, 17), base_demand=50.0, min_quality=55.0, wtp=20.0),
    dict(name="Plant nursery", pos=(13, 14), base_demand=30.0, min_quality=70.0, wtp=26.0),
    dict(name="Community garden", pos=(7, 7), base_demand=15.0, min_quality=60.0, wtp=18.0),
    dict(name="Landscaper", pos=(16, 12), base_demand=25.0, min_quality=65.0, wtp=24.0),
    dict(name="Home gardeners", pos=(3, 9), base_demand=10.0, min_quality=60.0, wtp=22.0),
)
# Users beyond the five above repeat their profiles at these positions.
EXTRA_USER_POSITIONS = (
    (18, 1), (11, 19), (0, 5), (19, 14), (5, 1),
    (14, 1), (1, 19), (18, 10), (8, 19), (12, 12),
)


def user_specs(count):
    specs = list(USER_SPECS[:count])
    for index in range(len(USER_SPECS), count):
        template = USER_SPECS[index % len(USER_SPECS)]
        number = index // len(USER_SPECS) + 1
        specs.append(dict(
            template,
            name=f"{template['name']} {number}",
            pos=EXTRA_USER_POSITIONS[index - len(USER_SPECS)],
        ))
    return specs


SEASON_PEAKS = (30, 110)  # days of planting-season demand peaks
SEASON_HEIGHT = 0.4
SEASON_WIDTH = 12.0

# ---------------------------------------------------------------- authority
AUTHORITY_PERIOD = 7
CONTAMINATION_TARGET = 0.09
MAX_AWARENESS = 3
