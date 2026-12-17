"""Inviscid flow around the car: porous-wake potential flow, vortex filaments and wake turbulence.

Velocity is normalised by the free-stream speed U (flow along +x). The potential solve covers y >= 0
and is mirrored; vortices and turbulence are evaluated in full space.
"""

from dataclasses import dataclass
from typing import Callable

import numpy as np

from carviz.mesh import Mesh, triangles

COLUMN_JITTER = 1.37e-5


@dataclass(frozen=True)
class Grid:
    origin: tuple[float, float, float]
    h: float
    shape: tuple[int, int, int]

    def axis(self, k: int) -> np.ndarray:
        return self.origin[k] + self.h * np.arange(self.shape[k])

    def index(self, p: np.ndarray) -> np.ndarray:
        return np.clip(np.rint((p - np.asarray(self.origin)) / self.h).astype(int), 0, np.array(self.shape) - 1)

    def coords(self, p: np.ndarray) -> np.ndarray:
        return ((p - np.asarray(self.origin)) / self.h).T


@dataclass(frozen=True)
class Line:
    points: np.ndarray
    speed: np.ndarray


def voxelize(mesh: Mesh, grid: Grid) -> np.ndarray:
    """Nodes inside a closed mesh, by counting crossings of vertical rays through every node column."""
    tri = mesh.verts[triangles(mesh.faces)]
    ox, oy, oz = (o + COLUMN_JITTER * (k + 1) for k, o in enumerate(grid.origin))
    h = grid.h
    lo = np.ceil((tri[:, :, :2].min(axis=1) - (ox, oy)) / h).astype(int)
    hi = np.floor((tri[:, :, :2].max(axis=1) - (ox, oy)) / h).astype(int)
    span = np.maximum(hi - lo + 1, 0)
    toggles = np.zeros(grid.shape, dtype=np.int32)
    for sx in range(int(span[:, 0].max(initial=0))):
        for sy in range(int(span[:, 1].max(initial=0))):
            sel = (span[:, 0] > sx) & (span[:, 1] > sy)
            if not sel.any():
                continue
            i, j = lo[sel, 0] + sx, lo[sel, 1] + sy
            t = tri[sel]
            px, py = ox + i * h, oy + j * h
            a, b, c = t[:, 0], t[:, 1], t[:, 2]
            det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
            ok = np.abs(det) > 1e-15
            safe = np.where(ok, det, 1.0)
            l1 = ((px - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (py - a[:, 1])) / safe
            l2 = ((b[:, 0] - a[:, 0]) * (py - a[:, 1]) - (px - a[:, 0]) * (b[:, 1] - a[:, 1])) / safe
            hit = ok & (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1)
            hit &= (i >= 0) & (i < grid.shape[0]) & (j >= 0) & (j < grid.shape[1])
            z = a[:, 2] + l1 * (b[:, 2] - a[:, 2]) + l2 * (c[:, 2] - a[:, 2])
            k = np.clip(np.ceil((z - oz) / h).astype(int), 0, grid.shape[2])
            hit &= k < grid.shape[2]
            np.add.at(toggles, (i[hit], j[hit], k[hit]), 1)
    return (np.cumsum(toggles, axis=2) % 2) == 1


def surface_voxels(mesh: Mesh, grid: Grid) -> np.ndarray:
    """Nodes nearest to points spread over every triangle, so thin plates still block the flow."""
    tri = mesh.verts[triangles(mesh.faces)]
    out = np.zeros(grid.shape, bool)
    edge = np.max(np.linalg.norm(tri - np.roll(tri, 1, axis=1), axis=2), axis=1)
    steps = np.clip(np.ceil(edge / (0.5 * grid.h)).astype(int), 1, 64)
    for n in np.unique(steps):
        t = tri[steps == n]
        u, w = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, n + 1))
        keep = u + w <= 1
        u, w = u[keep], w[keep]
        pts = t[:, None, 0] + u[None, :, None] * (t[:, None, 1] - t[:, None, 0]) + w[None, :, None] * (t[:, None, 2] - t[:, None, 0])
        pts = pts.reshape(-1, 3)
        inside = np.all((pts >= np.asarray(grid.origin) - grid.h) & (pts <= np.asarray(grid.origin) + grid.h * np.array(grid.shape)), axis=1)
        idx = grid.index(pts[inside])
        out[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    return out


def solid_from_surface(surface: np.ndarray) -> np.ndarray:
    """Cells enclosed by a surface with gaps up to two cells wide: close the gaps, fill, then shrink back."""
    from scipy import ndimage

    filled = ~_fluid_reaching_boundary(~ndimage.binary_dilation(surface))
    return ndimage.binary_erosion(filled, border_value=0) | surface


def enclosed(surface: np.ndarray) -> np.ndarray:
    """Cells with surface somewhere along +-x, +-z, +y and -y; -y runs on into the mirrored half."""
    ahead = [np.flip(np.cumsum(np.flip(surface, a), axis=a), a) > 0 for a in (0, 1, 2)]
    behind = [np.cumsum(surface, axis=a) > 0 for a in (0, 2)]
    mirrored = surface.any(axis=1, keepdims=True)
    return np.logical_and.reduce(np.broadcast_arrays(*ahead, *behind, mirrored))


def _fluid_reaching_boundary(fluid: np.ndarray) -> np.ndarray:
    from scipy import ndimage

    labels, _ = ndimage.label(fluid)
    edge = np.concatenate([labels[0].ravel(), labels[-1].ravel(), labels[:, :, -1].ravel(), labels[:, -1].ravel()])
    keep = np.unique(edge[edge > 0])
    return np.isin(labels, keep)


def potential_flow(grid: Grid, solid: np.ndarray, porosity: np.ndarray, tol: float = 1e-7) -> np.ndarray:
    """Velocity (nx, ny, nz, 3) of div(k grad phi) = 0 with phi = x on the far field.

    Walls, the ground (z = min) and the symmetry plane (y = min) carry no flux. Velocity is k * grad(phi)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import cg

    fluid = _fluid_reaching_boundary(~solid)
    n = int(fluid.sum())
    ids = -np.ones(grid.shape, dtype=np.int64)
    ids[fluid] = np.arange(n)
    x = grid.axis(0)
    rows, cols, vals = [], [], []
    diag = np.zeros(n)
    rhs = np.zeros(n)
    k = porosity
    for axis in range(3):
        for step in (-1, 1):
            src = [slice(None)] * 3
            dst = [slice(None)] * 3
            if step == 1:
                src[axis], dst[axis] = slice(0, -1), slice(1, None)
            else:
                src[axis], dst[axis] = slice(1, None), slice(0, -1)
            p_ids, q_ids = ids[tuple(src)], ids[tuple(dst)]
            kf = 2 * k[tuple(src)] * k[tuple(dst)] / (k[tuple(src)] + k[tuple(dst)])
            both = (p_ids >= 0) & (q_ids >= 0)
            rows.append(p_ids[both])
            cols.append(q_ids[both])
            vals.append(-kf[both])
            np.add.at(diag, p_ids[both], kf[both])
            edge = [slice(None)] * 3
            edge[axis] = -1 if step == 1 else 0
            far_field = not (step == -1 and axis in (1, 2))
            if far_field:
                e_ids = ids[tuple(edge)]
                inside = e_ids >= 0
                ke = k[tuple(edge)][inside]
                np.add.at(diag, e_ids[inside], ke)
                ghost_x = np.broadcast_to(x.reshape(-1, 1, 1), grid.shape)[tuple(edge)][inside]
                if axis == 0:
                    ghost_x = ghost_x + step * grid.h
                np.add.at(rhs, e_ids[inside], ke * ghost_x)
    rows.append(np.arange(n))
    cols.append(np.arange(n))
    vals.append(diag)
    a = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr()
    guess = np.broadcast_to(x.reshape(-1, 1, 1), grid.shape)[fluid]
    precond = coo_matrix((1 / diag, (np.arange(n), np.arange(n))), shape=(n, n)).tocsr()
    phi_f, info = cg(a, rhs, x0=guess, rtol=tol, maxiter=8000, M=precond)
    if info != 0:
        raise RuntimeError(f"potential solve did not converge (cg info {info})")
    phi = np.where(fluid, 0.0, np.nan)
    phi[fluid] = phi_f
    return _velocity(phi, k, grid.h)


def _velocity(phi: np.ndarray, k: np.ndarray, h: float) -> np.ndarray:
    """Central differences, one-sided next to walls, zero inside walls; times porosity (Darcy flux)."""
    v = np.zeros(phi.shape + (3,))
    for axis in range(3):
        diff = np.diff(phi, axis=axis) / h
        before, after = [(0, 0)] * 3, [(0, 0)] * 3
        before[axis], after[axis] = (1, 0), (0, 1)
        pair = np.stack([np.pad(diff, before, constant_values=np.nan), np.pad(diff, after, constant_values=np.nan)])
        count = np.sum(~np.isnan(pair), axis=0)
        v[..., axis] = np.nansum(pair, axis=0) / np.maximum(count, 1)
    return v * k[..., None]


def sample(field: np.ndarray, grid: Grid, p: np.ndarray, mirror_y: bool = True) -> np.ndarray:
    """Trilinear sample of an (nx, ny, nz, c) field; y < 0 reads the mirror image with v_y negated."""
    from scipy.ndimage import map_coordinates

    q = np.array(p, dtype=float)
    neg = q[:, 1] < 0
    if mirror_y:
        q[:, 1] = np.abs(q[:, 1])
    c = grid.coords(q)
    out = np.stack([map_coordinates(field[..., i], c, order=1, mode="nearest") for i in range(field.shape[-1])], axis=1)
    if mirror_y and field.shape[-1] == 3:
        out[neg, 1] *= -1
    return out


def signed_distance(solid: np.ndarray, grid: Grid) -> np.ndarray:
    from scipy.ndimage import distance_transform_edt

    outside = distance_transform_edt(~solid) * grid.h
    inside = distance_transform_edt(solid) * grid.h
    return np.where(solid, -inside + 0.5 * grid.h, outside - 0.5 * grid.h)


def lamb_oseen_segment(p: np.ndarray, a: np.ndarray, b: np.ndarray, gamma: float, core: float) -> np.ndarray:
    """Velocity induced by a straight vortex segment a->b (Biot-Savart) with a Lamb-Oseen core."""
    r1, r2 = p - a, p - b
    seg = b - a
    cross = np.cross(r1, r2)
    c2 = np.einsum("ij,ij->i", cross, cross)
    n1, n2 = np.linalg.norm(r1, axis=1), np.linalg.norm(r2, axis=1)
    dist2 = c2 / max(seg @ seg, 1e-12)
    k = gamma / (4 * np.pi) * (seg @ (r1 / np.maximum(n1, 1e-12)[:, None]).T - seg @ (r2 / np.maximum(n2, 1e-12)[:, None]).T)
    core_factor = 1 - np.exp(-dist2 / core**2)
    return cross * (k * core_factor / np.maximum(c2, 1e-12))[:, None]


def curl_noise(rng: np.random.Generator, modes: int, scale: float) -> Callable[[np.ndarray], np.ndarray]:
    """Divergence-free random field: curl of a sum of random sine modes, unit-ish RMS."""
    kvec = rng.normal(size=(modes, 3)) / scale
    amp = rng.normal(size=(modes, 3))
    amp -= kvec * (np.einsum("ij,ij->i", amp, kvec) / np.einsum("ij,ij->i", kvec, kvec))[:, None]
    phase = rng.uniform(0, 2 * np.pi, modes)
    curl_amp = np.cross(kvec, amp) / np.sqrt(modes) * scale

    def field(p: np.ndarray) -> np.ndarray:
        return np.cos(p @ kvec.T + phase) @ curl_amp

    return field


def streamlines(seeds, velocity, grid: Grid, sdf: np.ndarray, step: float, max_len: float,
                wall: float | None = None, min_speed: float = 0.01) -> list[Line]:
    """Arc-length RK4 through the velocity callback, pushed out of walls along the distance gradient."""
    wall = 0.6 * grid.h if wall is None else wall
    grad = np.stack(np.gradient(sdf, grid.h), axis=-1)
    p = np.array(seeds, dtype=float)
    alive = np.ones(len(p), bool)
    trail, speeds = [p.copy()], [np.linalg.norm(velocity(p), axis=1)]
    upper = np.asarray(grid.origin) + grid.h * (np.array(grid.shape) - 1)

    def direction(q):
        v = velocity(q)
        s = np.linalg.norm(v, axis=1, keepdims=True)
        return v / np.maximum(s, 1e-9)

    for _ in range(int(max_len / step)):
        q = p[alive]
        k1 = direction(q)
        k2 = direction(q + 0.5 * step * k1)
        k3 = direction(q + 0.5 * step * k2)
        k4 = direction(q + step * k3)
        q = q + step / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        d = sample(sdf[..., None], grid, q, mirror_y=True)[:, 0]
        n = sample(grad, grid, q)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        push = np.maximum(wall - d, 0.0)
        q = q + n * push[:, None]
        p[alive] = q
        speed = np.linalg.norm(velocity(q), axis=1)
        out = (q[:, 0] > upper[0]) | (np.abs(q[:, 1]) > upper[1]) | (q[:, 2] > upper[2]) | (q[:, 2] < 0) | (speed < min_speed)
        idx = np.flatnonzero(alive)
        alive[idx[out]] = False
        trail.append(p.copy())
        full_speed = speeds[-1].copy()
        full_speed[idx] = speed
        speeds.append(full_speed)
        if not alive.any():
            break
    pts = np.stack(trail, axis=1)
    spd = np.stack(speeds, axis=1)
    lines = []
    for i in range(len(p)):
        moved = np.r_[True, np.any(np.diff(pts[i], axis=0) != 0, axis=1)]
        lines.append(Line(pts[i][moved], spd[i][moved]))
    return lines
