import json
import struct

import numpy as np

from carviz.gltf import read_glb


def write_glb(path, gltf: dict, binary: bytes) -> None:
    text = json.dumps(gltf).encode()
    text += b" " * (-len(text) % 4)
    binary += b"\0" * (-len(binary) % 4)
    body = struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(binary), b"BIN\0") + binary
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body)


def one_triangle_glb(path) -> None:
    pos = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], np.float32)
    idx = np.array([0, 1, 2], np.uint32)
    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [
            {"name": "root", "translation": [0, 0, 5], "children": [1]},
            {"name": "leaf", "mesh": 0, "scale": [2, 2, 2]},
        ],
        "meshes": [{"name": "leaf", "primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
        "materials": [{"name": "paint"}],
        "buffers": [{"byteLength": 48}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": 36, "byteStride": 12},
            {"buffer": 0, "byteOffset": 36, "byteLength": 12},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
            {"bufferView": 1, "componentType": 5125, "count": 3, "type": "SCALAR"},
        ],
    }
    write_glb(path, gltf, pos.tobytes() + idx.tobytes())


def test_should_read_triangles_in_world_space_with_their_names(tmp_path):
    path = tmp_path / "tri.glb"
    one_triangle_glb(path)
    [prim] = read_glb(path)
    assert prim.path == ("root", "leaf")
    assert (prim.mesh, prim.index) == (0, 0)
    assert prim.material == "paint"
    np.testing.assert_allclose(prim.verts, [[0, 0, 5], [2, 0, 5], [0, 2, 5]])
    np.testing.assert_array_equal(prim.faces, [[0, 1, 2]])


def test_should_refuse_a_file_that_is_not_binary_gltf(tmp_path):
    path = tmp_path / "bad.glb"
    path.write_bytes(b"not a model at all")
    try:
        read_glb(path)
    except ValueError as err:
        assert "glb" in str(err).lower()
    else:
        raise AssertionError("expected ValueError")
