import json
import struct

import numpy as np
import pytest

from app.api import pack_lines, parse_car, parse_wing


def test_should_accept_known_wing_names_only():
    assert parse_wing({"wing": ["high"]}) == "high"
    assert parse_wing({}) == "gt3rs"
    with pytest.raises(ValueError):
        parse_wing({"wing": ["../../etc/passwd"]})


def test_should_pack_lines_as_header_then_float_arrays():
    pts = np.arange(12, dtype=np.float32).reshape(4, 3)
    spd = np.array([1.0, 1.1, 0.9, 1.0], np.float32)
    blob = pack_lines(pts, spd, np.array([2, 2]), {"lift_area": 0.38})
    (n,) = struct.unpack("<I", blob[:4])
    header = json.loads(blob[4 : 4 + n])
    assert header["counts"] == [2, 2] and header["lift_area"] == 0.38
    body = np.frombuffer(blob[4 + n :], dtype=np.float32)
    assert np.allclose(body[:12], pts.ravel())
    assert np.allclose(body[12:], spd)


def test_should_accept_known_cars_only():
    assert parse_car({"car": ["mercedes-w17-2026"]}) == "mercedes-w17-2026"
    assert parse_car({}) == "porsche-992-gt3rs"
    with pytest.raises(ValueError):
        parse_car({"car": ["../../etc/passwd"]})
