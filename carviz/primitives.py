import numpy as np

from carviz.mesh import Mesh, cap_fan, grid_faces, revolve, signed_volume


def _outward(m: Mesh) -> Mesh:
    return m if signed_volume(m.verts, m.faces) > 0 else m.flipped()


def loft_rings(rings: np.ndarray) -> Mesh:
    """Closed solid through m rings of k points each (m, k, 3), ends capped with centre fans."""
    m, k, _ = rings.shape
    verts = np.concatenate([rings.reshape(-1, 3), rings[0].mean(axis=0)[None], rings[-1].mean(axis=0)[None]])
    first, last = np.arange(k), (m - 1) * k + np.arange(k)
    faces = np.concatenate([grid_faces(m, k), cap_fan(first[::-1], m * k), cap_fan(last, m * k + 1)])
    return _outward(Mesh(verts, faces))


def extrude_polygon(poly: np.ndarray, z0: float, z1: float) -> Mesh:
    """Prism from a star-shaped (x, y) polygon between heights z0 and z1."""
    poly = np.asarray(poly, dtype=float)
    ring = lambda z: np.column_stack([poly, np.full(len(poly), z)])
    return loft_rings(np.stack([ring(z0), ring(z1)]))


def ellipsoid(centre, radii, segments: int = 48, rings: int = 24) -> Mesh:
    phi = np.linspace(np.pi, 0.0, rings + 1)
    profile = np.column_stack([np.sin(phi), np.cos(phi)])
    profile[[0, -1], 0] = 0.0
    unit = revolve(profile, segments)
    return _outward(Mesh(unit.verts * np.asarray(radii, dtype=float) + np.asarray(centre, dtype=float), unit.faces))


def sector_solid(r0, r1, a0, a1, angle0, angle1, n: int = 24) -> Mesh:
    """Ring sector around the y axis: radii r0..r1, axial a0..a1, angles in the x-z plane."""
    t = np.linspace(angle0, angle1, n + 1)
    corners = np.array([[r0, a0], [r1, a0], [r1, a1], [r0, a1]])
    rings = np.stack([np.column_stack([corners[:, 0] * np.cos(a), corners[:, 1], corners[:, 0] * np.sin(a)]) for a in t])
    return loft_rings(rings)


def spoke(r_hub, r_rim, angle, depth_hub, depth_rim, w_hub=0.034, w_rim=0.024, thick=0.024, n=14) -> Mesh:
    """Tapered spoke in the x-z plane around the y axis, dished from depth_hub to depth_rim."""
    s = np.linspace(0.0, 1.0, n)
    r = r_hub + (r_rim - r_hub) * s
    a = depth_hub + (depth_rim - depth_hub) * np.sqrt(s)
    w = w_hub + (w_rim - w_hub) * s
    radial = np.array([np.cos(angle), np.sin(angle)])
    tangent = np.array([-np.sin(angle), np.cos(angle)])
    rings = []
    for ri, ai, wi in zip(r, a, w):
        pts = [(ri * radial + u * wi / 2 * tangent, ai + v * thick / 2) for u, v in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        rings.append([[p[0], d, p[1]] for p, d in pts])
    return loft_rings(np.array(rings))


def airfoil_section(chord: float, thickness: float, camber: float, pitch_deg: float, n: int = 40) -> np.ndarray:
    """Inverted (downforce) NACA-style section as (upper, lower) (n, 2) arrays of (x, z), LE at origin."""
    x = 0.5 * (1 - np.cos(np.linspace(0.0, np.pi, n)))
    t = 5 * thickness * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x**2 + 0.2843 * x**3 - 0.1036 * x**4)
    p = 0.4
    yc = np.where(x < p, camber / p**2 * (2 * p * x - x**2), camber / (1 - p) ** 2 * ((1 - 2 * p) + 2 * p * x - x**2))
    yc = -yc
    upper = np.column_stack([x, yc + t]) * chord
    lower = np.column_stack([x, yc - t]) * chord
    c, s = np.cos(np.radians(pitch_deg)), np.sin(np.radians(pitch_deg))
    rot = np.array([[c, -s], [s, c]])
    return upper @ rot.T, lower @ rot.T


def airfoil(chord, span, thickness, camber, pitch_deg, stations: int = 24, n: int = 40) -> Mesh:
    upper, lower = airfoil_section(chord, thickness, camber, pitch_deg, n)
    loop = np.concatenate([upper, lower[-2:0:-1]])
    ys = np.linspace(-span / 2, span / 2, stations)
    k = len(loop)
    verts = np.concatenate([np.column_stack([loop[:, 0], np.full(k, y), loop[:, 1]]) for y in ys])
    faces = [grid_faces(stations, k)]
    up_idx = np.arange(n)
    low_idx = np.concatenate([[0], np.arange(2 * n - 3, n - 1, -1), [n - 1]])
    for row, flip in ((0, True), (stations - 1, False)):
        base = row * k
        cap = np.stack([base + up_idx[:-1], base + up_idx[1:], base + low_idx[1:], base + low_idx[:-1]], axis=1)
        cap[0] = [cap[0, 0], cap[0, 1], cap[0, 2], -1]
        cap[-1] = [cap[-1, 0], cap[-1, 1], cap[-1, 3], -1]
        tri = cap[:, 3] < 0
        flipped_cap = cap.copy()
        flipped_cap[~tri] = cap[~tri][:, ::-1]
        flipped_cap[tri, :3] = cap[tri, :3][:, ::-1]
        faces.append(flipped_cap if flip else cap)
    return _outward(Mesh(verts, np.concatenate(faces)))


def prism_x(poly_yz: np.ndarray, x0: float, x1: float) -> Mesh:
    """Prism from a star-shaped (y, z) outline running along x from x0 to x1."""
    m = extrude_polygon(poly_yz, x0, x1)
    return _outward(Mesh(m.verts[:, [2, 0, 1]], m.faces))
