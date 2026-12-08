from .centralized import CentralizedStrategy
from .decentralized import DecentralizedStrategy
from .fixed import FixedStrategy

STRATEGY_CLASSES = {
    "fixed": FixedStrategy,
    "centralized": CentralizedStrategy,
    "decentralized": DecentralizedStrategy,
}

__all__ = ["STRATEGY_CLASSES"]
