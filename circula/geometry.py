from .config import CELL_KM, ROAD_FACTOR


def distance_km(a, b):
    """Road distance between two grid cells (Manhattan distance)."""
    return (abs(a[0] - b[0]) + abs(a[1] - b[1])) * CELL_KM * ROAD_FACTOR
