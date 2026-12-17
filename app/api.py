"""What the browser app asks for: cars, and flow lines for each car and rear-wing option."""

import json
import struct

import numpy as np

from carviz.wings import VARIANTS
from cars import catalog


class BadRequest(ValueError):
    pass


def parse_wing(query: dict) -> str:
    name = query.get("wing", ["gt3rs"])[0]
    if name not in VARIANTS:
        raise BadRequest(f"unknown wing '{name}'")
    return name


def parse_car(query: dict) -> str:
    car = query.get("car", [next(iter(catalog.CARS))])[0]
    if car not in catalog.CARS:
        raise BadRequest(f"unknown car '{car}'")
    return car


def pack_lines(points: np.ndarray, speed: np.ndarray, counts: np.ndarray, extra: dict) -> bytes:
    header = json.dumps({"counts": [int(c) for c in counts], **extra}).encode()
    header += b" " * (-len(header) % 4)
    return struct.pack("<I", len(header)) + header + points.astype("<f4").tobytes() + speed.astype("<f4").tobytes()
