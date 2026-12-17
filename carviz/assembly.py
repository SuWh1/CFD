from dataclasses import dataclass

import numpy as np

from carviz.mesh import Mesh, merge, revolve, signed_volume, vertex_normals
from carviz.primitives import airfoil, airfoil_section, ellipsoid, extrude_polygon, loft_rings

AXIS_Z_TO_X = np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
Y = np.array([0.0, 1.0, 0.0])


@dataclass(frozen=True)
class HeadlightSpec:
    centre: tuple[float, float, float]
    radii: tuple[float, float, float]
    sink: float


@dataclass(frozen=True)
class WingSpec:
    le_x: float
    le_z: float
    chord: float
    span: float
    thickness: float
    camber: float
    pitch_deg: float
    endplate: tuple[float, float, float, float]
    upright_y: float
    upright_xz: tuple[tuple[float, float], ...]
    deck_z: float


def _outward(m: Mesh) -> Mesh:
    return m if signed_volume(m.verts, m.faces) > 0 else m.flipped()


def frame_on_surface(body: Mesh, point: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Nearest body vertex and a right-handed basis (u along +x on the surface, v, outward normal)."""
    idx = int(np.argmin(np.linalg.norm(body.verts - point, axis=1)))
    n = vertex_normals(body.verts, body.faces)[idx]
    u = np.array([1.0, 0.0, 0.0]) - n * n[0]
    u /= np.linalg.norm(u)
    return body.verts[idx], np.column_stack([u, np.cross(n, u), n])


def headlight(body: Mesh, spec: HeadlightSpec, side: int) -> tuple[Mesh, Mesh]:
    origin, basis = frame_on_surface(body, np.asarray(spec.centre, dtype=float))
    n = basis[:, 2]
    ru, rv, rn = spec.radii
    place = lambda m, sink: Mesh(m.verts @ basis.T + origin - n * sink, m.faces)
    lens = place(ellipsoid((0, 0, 0), (ru, rv, rn)), spec.sink)
    bowl = place(ellipsoid((0, 0, 0), (0.86 * ru, 0.86 * rv, 0.7 * rn)), spec.sink + 0.006)
    return (lens, bowl) if side > 0 else (lens.mirrored_y(), bowl.mirrored_y())


def bar(p0: np.ndarray, p1: np.ndarray, width: float, thick: float, width_dir=None) -> Mesh:
    p0, p1 = np.asarray(p0, dtype=float), np.asarray(p1, dtype=float)
    axis = (p1 - p0) / np.linalg.norm(p1 - p0)
    w = np.cross(axis, Y) if width_dir is None else np.asarray(width_dir, dtype=float)
    if np.linalg.norm(w) < 1e-9:
        w = np.cross(axis, np.array([0.0, 0.0, 1.0]))
    w = w - axis * (w @ axis)
    w /= np.linalg.norm(w)
    t = np.cross(axis, w)
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    ring = lambda p: np.array([p + a * width / 2 * w + b * thick / 2 * t for a, b in corners])
    return loft_rings(np.stack([ring(p0), ring(p1)]))


def tube_x(x0: float, x1: float, centre: tuple[float, float], r_out: float, r_in: float, segments: int = 48) -> Mesh:
    profile = np.array([[r_in, x0], [r_out, x0], [r_out, x1], [r_in, x1]])
    return revolve(profile, segments, closed=True).transformed(AXIS_Z_TO_X).translated((0.0, *centre))


def xz_plate(poly_xz: np.ndarray, y0: float, y1: float) -> Mesh:
    m = extrude_polygon(poly_xz, y0, y1)
    return _outward(Mesh(m.verts[:, [0, 2, 1]], m.faces))


def wing(spec: WingSpec) -> dict[str, Mesh]:
    plane = airfoil(spec.chord, spec.span, spec.thickness, spec.camber, spec.pitch_deg).translated((spec.le_x, 0.0, spec.le_z))
    upper, _ = airfoil_section(spec.chord, spec.thickness, spec.camber, spec.pitch_deg)
    te = upper[-1] + np.array([spec.le_x, spec.le_z])
    gurney = bar((te[0], -spec.span / 2, te[1] - 0.004), (te[0], spec.span / 2, te[1] - 0.004), 0.022, 0.004, width_dir=(0, 0, 1))
    cx, cz, ax, az = spec.endplate
    t = np.linspace(0, 2 * np.pi, 64, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    oval = np.column_stack([cx + ax * np.sign(c) * np.abs(c) ** 0.5, cz + az * np.sign(s) * np.abs(s) ** 0.5])
    half = spec.span / 2
    plates = merge(xz_plate(oval, half, half + 0.006), xz_plate(oval, -half - 0.006, -half))
    pts = [np.array(p) for p in spec.upright_xz]
    bars = []
    for y in (spec.upright_y, -spec.upright_y):
        loop = pts + [pts[0]]
        for a, b in zip(loop[:-1], loop[1:]):
            bars.append(bar((a[0], y, a[1]), (b[0], y, b[1]), width=0.022, thick=0.012))
        mid_bottom, mid_top = (pts[0] + pts[3]) / 2, (pts[1] + pts[2]) / 2
        bars.append(bar((mid_bottom[0], y, mid_bottom[1]), (mid_top[0], y, mid_top[1]), width=0.018, thick=0.012))
    return {"wing": merge(plane, gurney), "endplates": plates, "uprights": merge(*bars)}
