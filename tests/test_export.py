import numpy as np

from carviz.export import Part, load_parts, save_parts
from carviz.mesh import Mesh


def test_should_round_trip_parts_with_material_and_role(tmp_path):
    mesh = Mesh(np.arange(9, dtype=float).reshape(3, 3), np.array([[0, 1, 2, -1]]))
    path = tmp_path / "parts.npz"
    save_parts(path, [Part("body", mesh, "paint"), Part("arch_fl", mesh, "none", role="cutter")])
    parts = load_parts(path)
    assert [p.name for p in parts] == ["body", "arch_fl"]
    assert parts[1].role == "cutter"
    assert parts[0].material == "paint"
    assert np.array_equal(parts[0].mesh.verts, mesh.verts)
    assert np.array_equal(parts[0].mesh.faces, mesh.faces)
