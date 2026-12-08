import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from circula import CirculaModel  # noqa: E402


@pytest.fixture
def model():
    return CirculaModel(strategy="decentralized", seed=7)
