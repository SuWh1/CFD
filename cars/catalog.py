"""Cars the wind tunnel can load: downloaded glTF models placed in the car frame.

Car frame: nose at x = 0, tail toward +x, ground at z = 0, centred on y = 0, in metres.
"""

from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from functools import cache
from pathlib import Path

import numpy as np

from carviz.assembly import WingSpec
from carviz.export import Part
from carviz.gltf import Primitive, read_glb
from carviz.mesh import Mesh
from carviz.wings import VARIANTS, wing_gamma, wing_variant
from cars import porsche_992_gt3rs

ROOT = Path(__file__).resolve().parent.parent
MATERIAL_WORDS = (
    ("calliper", "caliper"), ("caliper", "caliper"), ("disc", "disc"), ("brake", "disc"),
    ("tread", "tire"), ("sidewall", "tire"), ("tyre", "tire"), ("tire", "tire"),
    ("wheel", "rim"), ("window", "window"), ("glass", "window"), ("glss", "window"), ("glaa", "window"),
    ("light", "light"), ("lamp", "light"), ("led", "light"),
    ("interior", "interior"), ("int_color", "interior"), ("seat", "interior"), ("cinture", "interior"),
    ("chrome", "chrome"), ("paint", "paint"), ("coloured", "paint"), ("colored", "paint"),
)
WING_CHORD_MAX = 0.55


def by_material_name(path: tuple[str, ...], material: str) -> str:
    name = material.lower()
    return next((studio for key, studio in MATERIAL_WORDS if key in name), "carbon")


@dataclass(frozen=True)
class Ride:
    """The real car's tyre radii and ground clearance (m), for a model built with other ones."""

    front_tyre: float
    rear_tyre: float
    clearance: float


@dataclass(frozen=True)
class Credit:
    author: str
    licence: str
    url: str


@dataclass(frozen=True)
class CarSpec:
    id: str
    name: str
    tag: str
    scale: float
    wing_box: tuple[tuple[float, float], tuple[float, float]]
    classify: Callable[[tuple[str, ...], str], str] = by_material_name
    wing_lift: float = 1.0
    ride: Ride | None = None
    credit: Credit | None = None

    @property
    def model(self) -> Path:
        return ROOT / "reference" / self.id / "model.glb"


CARS = {
    spec.id: spec
    for spec in (
        # wing_lift sets each rear wing's circulation from published downforce, see ASSETS.md "Downforce"
        # 275/35 ZR20 and 335/30 ZR21 tyres, 100 mm ground clearance: Porsche's GT3 RS data
        CarSpec("porsche-992-gt3rs", "Porsche 911 GT3 RS", "992", 1.0, ((4.0, 4.56), (1.19, 1.42)), porsche_992_gt3rs.classify,
                ride=Ride(front_tyre=0.3504, rear_tyre=0.3672, clearance=0.100),
                credit=Credit("Black Snow", "CC BY 4.0", "https://sketchfab.com/3d-models/porsche-gt3-rs-e738eae819c34d19a31dd066c45e0f3d")),
        CarSpec("amg-gt3-2020", "Mercedes-AMG GT3", "2020", 100.0, ((4.15, 4.80), (1.06, 1.35)), wing_lift=1.34,
                credit=Credit("Ddiaz Design", "CC BY-NC-SA 4.0", "https://sketchfab.com/3d-models/2020-mercedes-benz-amg-gt3-758daf8084624e8faefa509e845607bd")),
        CarSpec("amg-gt-black-series-2021", "AMG GT Black Series", "2021", 100.0, ((3.98, 4.65), (1.05, 1.33)), wing_lift=1.34,
                credit=Credit("Ddiaz Design", "CC BY-NC-SA 4.0", "https://sketchfab.com/3d-models/2021-mercedes-benz-amg-gt-black-series-df992f65277e4865a2531408a6f7c096")),
        CarSpec("mercedes-w17-2026", "Mercedes W17", "F1 2026", 1.0, ((4.82, 5.45), (0.80, 1.10)), wing_lift=2.9,
                credit=Credit("Dave Love", "CC BY 4.0", "https://sketchfab.com/3d-models/2026-mercedes-w17-b806f1e70aa343219e7158169549b97b")),
    )
}


def spec_of(car: str) -> CarSpec:
    if car not in CARS:
        raise ValueError(f"unknown car '{car}', choose one of {sorted(CARS)}")
    return CARS[car]


@cache
def _model(car: str) -> tuple[np.ndarray, tuple[Primitive, ...]]:
    """glTF-to-car-frame matrix (glTF is y-up with the nose toward +z) and the primitives moved by it."""
    spec = spec_of(car)
    raw = read_glb(spec.model)
    v = np.concatenate([p.verts for p in raw]) * spec.scale
    k = spec.scale
    matrix = np.array([
        [0.0, 0.0, -k, v[:, 2].max()],
        [-k, 0.0, 0.0, (v[:, 0].max() + v[:, 0].min()) / 2],
        [0.0, k, 0.0, -v[:, 1].min()],
        [0.0, 0.0, 0.0, 1.0],
    ])
    moved = tuple(
        Primitive(p.path, p.material, p.verts @ matrix[:3, :3].T + matrix[:3, 3], p.faces, p.mesh, p.index) for p in raw
    )
    return matrix, moved


WHEEL_PARTS = ("tire", "rim", "disc", "caliper")
WHEEL_SHARE = 0.9
WHEEL_MARGIN = 0.05
TYRE_GAP = 0.01


def _inside_wheels(v: np.ndarray, wheels) -> np.ndarray:
    inside = np.zeros(len(v), bool)
    for w in wheels:
        inside |= ((v[:, 1] > min(w.y0, w.y1) - WHEEL_MARGIN) & (v[:, 1] < max(w.y0, w.y1) + WHEEL_MARGIN)
                   & (np.hypot(v[:, 0] - w.x, v[:, 2] - w.z) < w.radius))
    return inside


@cache
def ride_plan(car: str) -> dict | None:
    """How the app and the solver set the model on the real car's tyres and ride height.

    The body drops by `drop`; each wheel-borne point follows its nearest corner: to + scale * (point - from).
    Body points the resized tyres would cut, such as arch linings, move to `nudges` [mesh, index, ids, points].
    """
    spec = spec_of(car)
    if spec.ride is None:
        return None
    _, prims = _model(car)
    classes = [spec.classify(p.path, p.material) for p in prims]
    old = find_wheels([Part(p.path[-1], _compact(p.verts, p.faces), c) for p, c in zip(prims, classes) if c in SPINNING])
    moving = [c in WHEEL_PARTS or _inside_wheels(p.verts, old).mean() >= WHEEL_SHARE for p, c in zip(prims, classes)]
    body = np.concatenate([p.verts for p, m in zip(prims, moving) if not m])
    front, rear = min(old, key=lambda w: w.x), max(old, key=lambda w: w.x)
    between = body[(body[:, 0] > front.x + front.radius) & (body[:, 0] < rear.x - rear.radius)]
    drop = float(between[:, 2].min() - spec.ride.clearance)
    mid = (front.x + rear.x) / 2

    def corner(w: Wheel) -> dict:
        radius = spec.ride.front_tyre if w.x < mid else spec.ride.rear_tyre
        y = (w.y0 + w.y1) / 2
        return {"from": [w.x, y, w.z - drop], "to": [w.x, y, radius], "scale": radius / w.radius}

    corners = [corner(w) for w in old]
    nudges = [n for p, m in zip(prims, moving) if not m for n in _nudge(p, drop, old, corners)]
    return {"drop": drop, "corners": corners, "nudges": nudges,
            "parts": [[p.mesh, p.index] for p, m in zip(prims, moving) if m]}


def _nudge(prim: Primitive, drop: float, old, corners: list[dict]) -> list[list]:
    v = prim.verts - [0.0, 0.0, drop]
    out, hit = v.copy(), np.zeros(len(v), bool)
    for w, c in zip(old, corners):
        cx, cy, radius = c["to"]
        d = np.hypot(v[:, 0] - cx, v[:, 2] - radius)
        clear = np.hypot(prim.verts[:, 0] - w.x, prim.verts[:, 2] - w.z) >= w.radius
        cut = clear & (np.abs(v[:, 1] - cy) < c["scale"] * abs(w.y1 - w.y0) / 2) & (d < radius + TYRE_GAP)
        push = (radius + TYRE_GAP) / np.maximum(d[cut], 1e-9)
        out[cut, 0] = cx + (v[cut, 0] - cx) * push
        out[cut, 2] = radius + (v[cut, 2] - radius) * push
        hit |= cut
    return [[prim.mesh, prim.index, np.flatnonzero(hit).tolist(), out[hit].tolist()]] if hit.any() else []


def ride_point(verts: np.ndarray, plan: dict) -> np.ndarray:
    """Wheel-borne points, given after the body drop, moved to their resized wheel."""
    origin = np.array([c["from"] for c in plan["corners"]])
    to = np.array([c["to"] for c in plan["corners"]])
    scale = np.array([c["scale"] for c in plan["corners"]])
    near = np.argmin(((verts[:, None, :] - origin[None]) ** 2).sum(-1), axis=1)
    return to[near] + scale[near, None] * (verts - origin[near])


@cache
def _placed(car: str) -> tuple[np.ndarray, tuple[Primitive, ...]]:
    """The model in the car frame, on the real car's tyres and ride height when they are known."""
    matrix, prims = _model(car)
    plan = ride_plan(car)
    if plan is None:
        return matrix, prims
    matrix = matrix.copy()
    matrix[2, 3] -= plan["drop"]
    moving = {tuple(k) for k in plan["parts"]}
    nudged = {(mesh, index): (ids, points) for mesh, index, ids, points in plan["nudges"]}
    drop = np.array([0.0, 0.0, plan["drop"]])

    def placed(p: Primitive) -> Primitive:
        v = p.verts - drop
        if (p.mesh, p.index) in moving:
            return replace(p, verts=ride_point(v, plan))
        if (p.mesh, p.index) in nudged:
            ids, points = nudged[(p.mesh, p.index)]
            v[ids] = points
        return replace(p, verts=v)

    return matrix, tuple(placed(p) for p in prims)


def _wing_mask(car: str, prim: Primitive) -> np.ndarray:
    (x0, x1), (z0, z1) = spec_of(car).wing_box
    plan = ride_plan(car)
    if plan:
        z0, z1 = z0 - plan["drop"], z1 - plan["drop"]
    tri = prim.verts[prim.faces]
    return np.all((tri[..., 0] >= x0) & (tri[..., 0] <= x1) & (tri[..., 2] >= z0) & (tri[..., 2] <= z1), axis=1)


@cache
def _wing_verts(car: str) -> np.ndarray:
    _, prims = _placed(car)
    return np.concatenate([p.verts[p.faces[_wing_mask(car, p)]].reshape(-1, 3) for p in prims])


@cache
def wing_spec(car: str) -> WingSpec:
    v = _wing_verts(car)
    chord = min(np.ptp(v[:, 0]), WING_CHORD_MAX)
    return WingSpec(
        le_x=float(v[:, 0].min()), le_z=float(np.median(v[:, 2])), chord=float(chord), span=float(np.ptp(v[:, 1])),
        thickness=0.12, camber=0.07, pitch_deg=8.0, endplate=(0.0, 0.0, 0.0, 0.0), upright_y=0.0, upright_xz=(),
        deck_z=float(v[:, 2].min()),
    )


def wing_pivot(car: str) -> tuple[float, float]:
    w = wing_spec(car)
    return (w.le_x + 0.25 * w.chord, w.le_z)


def wing_pose(verts: np.ndarray, pivot: tuple[float, float], delta_deg: float) -> np.ndarray:
    """Turn about the pivot; a positive angle lifts the trailing edge (more downforce)."""
    t = -np.radians(delta_deg)
    px, pz = pivot
    dx, dz = verts[:, 0] - px, verts[:, 2] - pz
    return np.column_stack([px + dx * np.cos(t) + dz * np.sin(t), verts[:, 1], pz - dx * np.sin(t) + dz * np.cos(t)])


def _compact(verts: np.ndarray, faces: np.ndarray) -> Mesh:
    used, inverse = np.unique(faces, return_inverse=True)
    tri = inverse.reshape(-1, 3)
    return Mesh(verts[used], np.column_stack([tri, -np.ones(len(tri), np.int64)]))


def parts(car: str, wing: str = "gt3rs") -> list[Part]:
    spec = spec_of(car)
    wing_variant(wing_spec(car), wing)
    delta = VARIANTS[wing]
    _, prims = _placed(car)
    out = []
    for p in prims:
        mask = _wing_mask(car, p)
        if (~mask).any():
            out.append(Part(p.path[-1], _compact(p.verts, p.faces[~mask]), spec.classify(p.path, p.material)))
        if mask.any():
            mesh = _compact(p.verts, p.faces[mask])
            if delta:
                mesh = Mesh(wing_pose(mesh.verts, wing_pivot(car), delta), mesh.faces)
            out.append(Part(f"{p.path[-1]}_wing", mesh, "wing"))
    return out


@dataclass(frozen=True)
class Wheel:
    """A wheel as a cylinder across the car: axle at (x, z), tread from y0 to y1, metres."""

    x: float
    z: float
    radius: float
    y0: float
    y1: float
    tyre: float


SPINNING = ("tire", "rim")


def find_wheels(parts) -> list[Wheel]:
    """Wheels from the tyre and rim parts, split by axle and side, so one mesh may hold all four."""
    found = [p.mesh.verts for p in parts if p.material in SPINNING]
    if not found:
        return []
    v = np.concatenate(found)
    split = (v[:, 0].min() + v[:, 0].max()) / 2
    out = []
    for front in (True, False):
        for left in (True, False):
            g = v[((v[:, 0] < split) == front) & ((v[:, 1] < 0) == left)]
            if len(g):
                lo, hi = g.min(0), g.max(0)
                x, z, r = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2, (hi[2] - lo[2]) / 2
                out.append(Wheel(float(x), float(z), float(r), float(lo[1]), float(hi[1]), rim_reach(parts, x, z, r, lo[1], hi[1])))
    return out


def rim_reach(parts, x: float, z: float, radius: float, y0: float, y1: float) -> float:
    """Outer edge of the rim pieces that join the hub; some models keep the tyre in the rim's mesh, beyond this edge."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    reach, own_tyres = 0.0, any(p.material == "tire" for p in parts)
    for p in parts:
        if p.material != "rim":
            continue
        v, f = p.mesh.verts, p.mesh.faces
        pairs = np.concatenate([f[:, [i, (i + 1) % f.shape[1]]] for i in range(f.shape[1])])
        pairs = pairs[(pairs >= 0).all(1)]
        _, label = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), shape=(len(v), len(v))), directed=False)
        r = np.hypot(v[:, 0] - x, v[:, 2] - z)
        inside = (v[:, 1] >= y0 - 0.02) & (v[:, 1] <= y1 + 0.02) & (r <= 1.05 * radius)
        lo, hi = np.full(label.max() + 1, np.inf), np.zeros(label.max() + 1)
        np.minimum.at(lo, label[inside], r[inside])
        np.maximum.at(hi, label[inside], r[inside])
        hub = np.isfinite(lo) if own_tyres else lo < 0.5 * radius
        if hub.any():
            reach = max(reach, float(hi[hub].max()))
    return reach or float(radius)


@cache
def wheels(car: str) -> tuple[Wheel, ...]:
    return tuple(find_wheels(parts(car)))


def dims(car: str) -> tuple[float, float, float]:
    _, prims = _placed(car)
    v = np.concatenate([p.verts for p in prims])
    return float(v[:, 0].max()), float(np.ptp(v[:, 1])), float(v[:, 2].max())


def wing_circulation(car: str, wing: str) -> float:
    """Circulation over inlet speed (m) of the rear wing at the named setting."""
    base = wing_spec(car)
    return wing_gamma(wing_variant(base, wing), base=base) * spec_of(car).wing_lift


def lift_area(car: str, wing: str) -> float:
    """Gamma/U times span (m^2): downforce = 1.225 * U^2 * this (Kutta-Joukowski)."""
    return wing_circulation(car, wing) * wing_spec(car).span


def app_payload(car: str) -> dict:
    spec = spec_of(car)
    matrix, prims = _placed(car)
    wing = [[p.mesh, p.index, np.flatnonzero(_wing_mask(car, p)).tolist()] for p in prims]
    return {
        "id": car, "name": spec.name, "tag": spec.tag, "matrix": matrix.ravel().tolist(), "dims": dims(car),
        "studio": [[p.mesh, p.index, spec.classify(p.path, p.material)] for p in prims],
        "wing": {"pivot": wing_pivot(car), "triangles": [w for w in wing if w[2]]},
        "lift": {name: lift_area(car, name) for name in VARIANTS},
        "wheels": [asdict(w) for w in wheels(car)],
        "ride": ride_plan(car),
        "credit": asdict(spec.credit) if spec.credit else None,
    }
