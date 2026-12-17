"""Porsche 911 GT3 RS (991.1, 2016), digitised from the getoutlines.com blueprint.

Knots are blueprint pixels: x along the side view, z as side-view rows, widths as
top-view pixels from the centre line. Official dimensions set the scales.
"""

from dataclasses import dataclass

import numpy as np

from carviz.assembly import HeadlightSpec, WingSpec
from carviz.body import BodyRails
from carviz.curves import Rail

LENGTH, WIDTH, HEIGHT, WHEELBASE = 4.545, 1.880, 1.291, 2.456
BLUEPRINT = "reference/porsche-911-gt3-rs-991-2016.png"

PX_FRONT, PX_REAR = 480.0, 1478.0
PX_GROUND, PX_ROOF = 294.5, 6.0
PX_GROUND_REAR = 646.0
PX_MAX_HALF_WIDTH = 217.0
SX = LENGTH / (PX_REAR - PX_FRONT)
SZ = HEIGHT / (PX_GROUND - PX_ROOF)
SY = (WIDTH / 2) / PX_MAX_HALF_WIDTH


def mx(px):
    return (np.asarray(px, dtype=float) - PX_FRONT) * SX


def mz(px):
    return (PX_GROUND - np.asarray(px, dtype=float)) * SZ


def my(px):
    return np.asarray(px, dtype=float) * SY


def _rail(knots, convert) -> Rail:
    xs, vs = zip(*knots)
    return Rail(mx(xs), convert(vs))


TOP_CENTRE = [(486, 214), (488, 201), (492, 192), (496, 187), (500, 183), (506, 178), (515, 175),
              (530, 172), (560, 164), (600, 154), (650, 141), (700, 127), (740, 114), (775, 102),
              (800, 89), (850, 64), (900, 39), (930, 25), (950, 16), (980, 10), (1010, 6), (1040, 6),
              (1070, 7), (1100, 11), (1140, 18), (1180, 24), (1220, 35), (1260, 45), (1300, 58),
              (1335, 69), (1360, 76), (1380, 85), (1400, 95), (1430, 108), (1450, 116), (1460, 123),
              (1466, 131), (1471, 139), (1475, 147), (1478, 160)]
UPPER_Y = [(486, 55), (506, 80), (548, 94), (600, 111), (700, 143), (780, 163), (800, 165), (850, 155),
           (900, 142), (945, 131), (1000, 127), (1100, 126), (1180, 118), (1260, 110), (1340, 104),
           (1400, 102), (1450, 95), (1478, 50)]
UPPER_Z = [(486, 215), (506, 179), (530, 173), (600, 155), (700, 128), (780, 101), (800, 92), (850, 66),
           (900, 41), (945, 22), (1000, 13), (1100, 17), (1180, 29), (1260, 49), (1335, 72), (1400, 98),
           (1450, 119), (1478, 160)]
CREST_Y = [(486, 75), (506, 110), (530, 135), (560, 148), (600, 155), (650, 161), (700, 166), (780, 171),
           (900, 172), (1000, 172), (1100, 172), (1200, 176), (1300, 173), (1400, 164), (1440, 156),
           (1460, 140), (1478, 70)]
CREST_Z = [(486, 212), (500, 185), (530, 166), (560, 150), (600, 136), (650, 118), (700, 110), (740, 103),
           (780, 101), (900, 104), (1000, 104), (1100, 101), (1200, 103), (1300, 108), (1400, 118),
           (1450, 124), (1478, 150)]
HALF_WIDTH = [(486, 92), (490, 101), (495, 111), (500, 119.5), (510, 137.5), (520, 153.5), (530, 166.5),
              (540, 174.5), (550, 178.5), (570, 184.5), (600, 190), (620, 196), (640, 200), (700, 201),
              (770, 200), (800, 197), (830, 194), (900, 193.5), (1050, 194), (1100, 196), (1140, 204),
              (1170, 212), (1200, 215.5), (1250, 217), (1300, 216.5), (1330, 215), (1350, 211),
              (1380, 205), (1410, 199), (1440, 191), (1455, 172), (1461, 155), (1467, 136), (1473, 112),
              (1476, 96), (1478, 82)]
WIDEST_Z = [(486, 245), (520, 238), (600, 215), (700, 205), (800, 195), (950, 190), (1100, 190),
            (1200, 185), (1300, 185), (1400, 192), (1450, 200), (1478, 205)]
TUCK = [(486, 8), (800, 12), (1400, 12), (1478, 8)]
SILL_Z = [(486, 258), (600, 255), (800, 250), (1200, 250), (1400, 240), (1478, 222)]
BOTTOM_INSET = [(486, 20), (800, 30), (1400, 30), (1478, 20)]
FULL_Y = [(486, 0.6), (700, 0.8), (900, 0.82), (1100, 0.85), (1250, 0.9), (1478, 0.7)]
FULL_Z = [(486, 0.3), (700, 0.35), (900, 0.3), (1100, 0.3), (1250, 0.25), (1478, 0.3)]
BOTTOM_Z = [(486, 262), (500, 266), (640, 268), (780, 265), (1180, 261), (1320, 256), (1360, 254),
            (1400, 249), (1440, 238), (1460, 234), (1478, 228)]


def body_rails() -> BodyRails:
    return BodyRails(
        x_front=float(mx(486)),
        x_rear=float(mx(1478)),
        zc=_rail(TOP_CENTRE, mz),
        yu=_rail(UPPER_Y, my),
        zu=_rail(UPPER_Z, mz),
        yk=_rail(CREST_Y, my),
        zk=_rail(CREST_Z, mz),
        w=_rail(HALF_WIDTH, my),
        zw=_rail(WIDEST_Z, mz),
        tuck=_rail(TUCK, my),
        zs=_rail(SILL_Z, mz),
        inset=_rail(BOTTOM_INSET, my),
        zb=_rail(BOTTOM_Z, mz),
        full_y=_rail(FULL_Y, lambda v: np.asarray(v, dtype=float)),
        full_z=_rail(FULL_Z, lambda v: np.asarray(v, dtype=float)),
    )


@dataclass(frozen=True)
class Wheel:
    x: float
    z: float
    radius: float
    width: float
    rim_radius: float
    outer_y: float
    arch_radius: float


WHEELS = {
    "front": Wheel(x=float(mx(710.5)), z=float(mz(218.5)), radius=0.3468, width=0.265,
                   rim_radius=0.254, outer_y=0.862, arch_radius=0.392),
    "rear": Wheel(x=float(mx(1249.0)), z=float(mz(214.0)), radius=0.3642, width=0.325,
                  rim_radius=0.2667, outer_y=0.925, arch_radius=0.390),
}


HEADLIGHT = HeadlightSpec(centre=(float(mx(585)), float(my(158)), float(mz(146))), radii=(0.2, 0.13, 0.02), sink=0.015)

WING = WingSpec(
    le_x=float(mx(1371)), le_z=float(mz(46)), chord=0.41, span=float(my(386)), thickness=0.15, camber=0.07,
    pitch_deg=8.0, endplate=(float(mx(1418)), float(mz(44)), 0.225, 0.07), upright_y=float(my(128)),
    upright_xz=((float(mx(1392)), float(mz(104))), (float(mx(1408)), float(mz(52))),
                (float(mx(1452)), float(mz(52))), (float(mx(1442)), float(mz(104)))),
    deck_z=float(mz(104)),
)

MIRROR = {"centre": (float(mx(902)), float(my(196)), float(mz(108))), "radii": (0.105, 0.072, 0.052),
          "stalk_from": (float(mx(900)), float(my(168)), float(mz(110)))}
EXHAUST = {"x0": float(mx(1455)), "x1": float(mx(1482)), "y": 0.062, "z": 0.30, "r_out": 0.046, "r_in": 0.039}
SPLITTER = {"x_tip": float(mx(480)), "x_back": float(mx(628)), "z0": float(mz(276)), "z1": float(mz(270))}

PX_FRONT_CENTRE = 233.0
FRONT_INTAKES_PX = [
    [(164, 230), (302, 230), (307, 241), (298, 260), (172, 260), (160, 241)],
    [(67, 214), (128, 214), (133, 240), (130, 250), (72, 250), (64, 235)],
]


def front_intakes() -> list[np.ndarray]:
    """Intake outlines in metres (y, z), both sides."""
    out = []
    for poly in FRONT_INTAKES_PX:
        px = np.array(poly, dtype=float)
        yz = np.column_stack([my(px[:, 0] - PX_FRONT_CENTRE), mz(px[:, 1])])
        out.append(yz)
        if abs(px[:, 0].mean() - PX_FRONT_CENTRE) > 1:
            out.append(yz[::-1] * np.array([-1.0, 1.0]))
    return out
