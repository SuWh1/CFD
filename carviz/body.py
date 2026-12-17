from dataclasses import dataclass

import numpy as np

from carviz.curves import Rail, symmetric_profile
from carviz.mesh import Mesh, cap_fan, grid_faces, signed_volume

HALF_COUNTS = [12, 16, 8, 8, 10, 6, 12]


@dataclass(frozen=True)
class BodyRails:
    """Cross-section rails along x (m). Section half, top to bottom:
    top centre (0, zc) -> upper edge (yu, zu) -> crest/belt (yk, zk) -> widest (w, zw)
    -> sill (w - tuck, zs) -> bottom edge (w - inset, zb) -> bottom centre (0, zb).
    A shoulder point sits between crest and widest at fractions (full_y, full_z) of that span."""

    x_front: float
    x_rear: float
    zc: Rail
    yu: Rail
    zu: Rail
    yk: Rail
    zk: Rail
    w: Rail
    zw: Rail
    tuck: Rail
    zs: Rail
    inset: Rail
    zb: Rail
    full_y: Rail
    full_z: Rail
    round_front: float = 0.06
    round_rear: float = 0.08


def half_section(r: BodyRails, x: float) -> np.ndarray:
    w, yk, zk, zw = float(r.w(x)), float(r.yk(x)), float(r.zk(x)), float(r.zw(x))
    shoulder = [yk + float(r.full_y(x)) * (w - yk), zk - float(r.full_z(x)) * (zk - zw)]
    return np.array(
        [
            [0.0, float(r.zc(x))],
            [float(r.yu(x)), float(r.zu(x))],
            [yk, zk],
            shoulder,
            [w, zw],
            [w - float(r.tuck(x)), float(r.zs(x))],
            [w - float(r.inset(x)), float(r.zb(x))],
            [0.0, float(r.zb(x))],
        ]
    )


def end_squash(r: BodyRails, x: float) -> float:
    t = min((x - r.x_front) / r.round_front, (r.x_rear - x) / r.round_rear, 1.0)
    t = max(t, 0.0)
    return max(np.sqrt(1.0 - (1.0 - t) ** 2), 0.04)


def section(r: BodyRails, x: float) -> np.ndarray:
    half = half_section(r, x)
    pts = symmetric_profile(half, HALF_COUNTS)
    mid = 0.5 * (half[0, 1] + half[-1, 1])
    pts[:, 1] = mid + (pts[:, 1] - mid) * end_squash(r, x)
    return pts


def stations(r: BodyRails, count: int) -> np.ndarray:
    q = 1.0 - np.cos(np.linspace(0.0, np.pi / 2, 16))
    uniform = np.linspace(r.x_front, r.x_rear, count)
    ends = np.concatenate([r.x_front + 4 * r.round_front * q, r.x_rear - 4 * r.round_rear * q])
    xs = np.unique(np.round(np.concatenate([uniform, ends]), 6))
    return xs[(xs >= r.x_front) & (xs <= r.x_rear)]


def loft_body(r: BodyRails, stations: int = 400) -> Mesh:
    xs = globals()["stations"](r, stations)
    rings = [section(r, x) for x in xs]
    cols = len(rings[0])
    verts = np.concatenate([np.column_stack([np.full(cols, x), ring]) for x, ring in zip(xs, rings)])
    faces = grid_faces(len(xs), cols)
    front_c, rear_c = len(verts), len(verts) + 1
    centre = lambda i: [xs[i], 0.0, float(rings[i][:, 1].mean())]
    verts = np.concatenate([verts, [centre(0), centre(-1)]])
    first = np.arange(cols)
    last = (len(xs) - 1) * cols + np.arange(cols)
    faces = np.concatenate([faces, cap_fan(first[::-1], front_c), cap_fan(last, rear_c)])
    mesh = Mesh(verts, faces)
    return mesh if signed_volume(mesh.verts, mesh.faces) > 0 else mesh.flipped()
