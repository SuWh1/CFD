from collections import Counter
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Mesh:
    """Vertices (n,3) and faces (m,4); a triangle has -1 as its 4th index."""

    verts: np.ndarray
    faces: np.ndarray

    def translated(self, offset) -> "Mesh":
        return Mesh(self.verts + np.asarray(offset, dtype=float), self.faces)

    def transformed(self, matrix) -> "Mesh":
        return Mesh(self.verts @ np.asarray(matrix, dtype=float).T, self.faces)

    def mirrored_y(self) -> "Mesh":
        flipped = self.faces.copy()
        quads = flipped[:, 3] >= 0
        flipped[quads] = flipped[quads][:, ::-1]
        flipped[~quads, :3] = flipped[~quads, :3][:, ::-1]
        return Mesh(self.verts * np.array([1.0, -1.0, 1.0]), flipped)

    def flipped(self) -> "Mesh":
        return Mesh(self.verts, self.mirrored_y().faces)


def merge(*meshes: Mesh) -> Mesh:
    verts, faces, offset = [], [], 0
    for m in meshes:
        verts.append(m.verts)
        faces.append(np.where(m.faces >= 0, m.faces + offset, -1))
        offset += len(m.verts)
    return Mesh(np.concatenate(verts), np.concatenate(faces))


def _edges(faces: np.ndarray) -> np.ndarray:
    quads = faces[:, 3] >= 0
    q, t = faces[quads], faces[~quads]
    pairs = [q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]], t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]
    return np.sort(np.concatenate(pairs), axis=1)


def edge_use_counts(faces: np.ndarray) -> dict[tuple[int, int], int]:
    return Counter(map(tuple, _edges(np.asarray(faces)).tolist()))


def triangles(faces: np.ndarray) -> np.ndarray:
    quads = faces[:, 3] >= 0
    q = faces[quads]
    return np.concatenate([faces[~quads, :3], q[:, [0, 1, 2]], q[:, [0, 2, 3]]])


def signed_volume(verts: np.ndarray, faces: np.ndarray) -> float:
    tri = verts[triangles(np.asarray(faces))]
    return float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6.0)


def vertex_normals(verts: np.ndarray, faces: np.ndarray) -> np.ndarray:
    tri = triangles(np.asarray(faces))
    fn = np.cross(verts[tri[:, 1]] - verts[tri[:, 0]], verts[tri[:, 2]] - verts[tri[:, 0]])
    acc = np.zeros_like(verts)
    for k in range(3):
        np.add.at(acc, tri[:, k], fn)
    return acc / np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)


def grid_faces(rows: int, cols: int, wrap_cols: bool = True) -> np.ndarray:
    """Quads joining a rows x cols vertex grid laid out row-major; columns wrap around."""
    r, c = np.meshgrid(np.arange(rows - 1), np.arange(cols if wrap_cols else cols - 1), indexing="ij")
    r, c = r.ravel(), c.ravel()
    c1 = (c + 1) % cols
    return np.stack([r * cols + c, r * cols + c1, (r + 1) * cols + c1, (r + 1) * cols + c], axis=1)


def cap_fan(ring: np.ndarray, centre: int) -> np.ndarray:
    nxt = np.roll(ring, -1)
    return np.stack([ring, nxt, np.full_like(ring, centre), np.full_like(ring, -1)], axis=1)


def revolve(profile: np.ndarray, segments: int, closed: bool = False) -> Mesh:
    """Spin an (r, z) profile around the z axis; points with r == 0 become single pole vertices."""
    profile = np.asarray(profile, dtype=float)
    theta = np.linspace(0.0, 2 * np.pi, segments, endpoint=False)
    verts, rings = [], []
    for r, z in profile:
        start = sum(len(v) for v in verts)
        if r <= 1e-12:
            verts.append(np.array([[0.0, 0.0, z]]))
            rings.append(np.full(segments, start))
        else:
            verts.append(np.stack([r * np.cos(theta), r * np.sin(theta), np.full(segments, z)], axis=1))
            rings.append(start + np.arange(segments))
    faces = []
    pairs = list(zip(range(len(rings) - 1), range(1, len(rings))))
    if closed:
        pairs.append((len(rings) - 1, 0))
    for a, b in pairs:
        ra, rb = rings[a], rings[b]
        ra1, rb1 = np.roll(ra, -1), np.roll(rb, -1)
        quad = np.stack([ra, rb, rb1, ra1], axis=1)
        if ra[0] == ra[1]:
            quad = np.stack([ra, rb, rb1, np.full(segments, -1)], axis=1)
        elif rb[0] == rb[1]:
            quad = np.stack([ra, rb, ra1, np.full(segments, -1)], axis=1)
        faces.append(quad)
    mesh = Mesh(np.concatenate(verts), np.concatenate(faces))
    return mesh if signed_volume(mesh.verts, mesh.faces) >= 0 else mesh.flipped()
