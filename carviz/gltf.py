"""Triangles out of a binary glTF (.glb), placed in world space, with node and material names."""

import json
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np

COMPONENTS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
TRIANGLES = 4


@dataclass(frozen=True)
class Primitive:
    path: tuple[str, ...]
    material: str
    verts: np.ndarray
    faces: np.ndarray
    mesh: int
    index: int


def _chunks(data: bytes) -> tuple[dict, bytes]:
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError("not a binary glTF (.glb) file")
    text_len, _ = struct.unpack_from("<I4s", data, 12)
    gltf = json.loads(data[20 : 20 + text_len])
    start = 20 + text_len
    bin_len = struct.unpack_from("<I", data, start)[0] if start + 8 <= len(data) else 0
    return gltf, data[start + 8 : start + 8 + bin_len]


def _accessor(gltf: dict, binary: bytes, index: int) -> np.ndarray:
    acc = gltf["accessors"][index]
    if "sparse" in acc or "bufferView" not in acc:
        raise ValueError(f"accessor {index}: sparse or empty accessors are not supported")
    view = gltf["bufferViews"][acc["bufferView"]]
    dtype = np.dtype(COMPONENTS[acc["componentType"]])
    width = WIDTH[acc["type"]]
    stride = view.get("byteStride") or dtype.itemsize * width
    offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    rows = np.ndarray((acc["count"], width), dtype, binary, offset, (stride, dtype.itemsize))
    return rows.copy()


def _local(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.array(node["matrix"], float).reshape(4, 4).T
    x, y, z, w = node.get("rotation", (0.0, 0.0, 0.0, 1.0))
    rot = np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])
    m = np.eye(4)
    m[:3, :3] = rot * np.asarray(node.get("scale", (1.0, 1.0, 1.0)), float)
    m[:3, 3] = node.get("translation", (0.0, 0.0, 0.0))
    return m


def read_glb(path) -> list[Primitive]:
    gltf, binary = _chunks(Path(path).read_bytes())
    nodes, materials = gltf["nodes"], gltf.get("materials", [])
    out: list[Primitive] = []
    stack = [(i, np.eye(4), ()) for i in gltf["scenes"][gltf.get("scene", 0)]["nodes"]]
    while stack:
        i, parent, names = stack.pop()
        node = nodes[i]
        world = parent @ _local(node)
        path_names = (*names, node.get("name", f"node{i}"))
        prims = gltf["meshes"][node["mesh"]]["primitives"] if "mesh" in node else []
        for k, prim in enumerate(prims):
            if prim.get("mode", TRIANGLES) != TRIANGLES:
                continue
            pos = _accessor(gltf, binary, prim["attributes"]["POSITION"]).astype(float)
            idx = _accessor(gltf, binary, prim["indices"]).ravel() if "indices" in prim else np.arange(len(pos))
            verts = pos @ world[:3, :3].T + world[:3, 3]
            material = materials[prim["material"]].get("name", "") if "material" in prim else ""
            out.append(Primitive(path_names, material, verts, idx.astype(np.int64).reshape(-1, 3), node["mesh"], k))
        stack.extend((c, world, path_names) for c in node.get("children", []))
    return out
