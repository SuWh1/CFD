import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from carviz.mesh import Mesh


@dataclass(frozen=True)
class Part:
    name: str
    mesh: Mesh
    material: str
    role: str = "visible"


def save_parts(path, parts: list[Part]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    arrays = {}
    for i, p in enumerate(parts):
        arrays[f"v{i}"] = p.mesh.verts.astype(np.float64)
        arrays[f"f{i}"] = p.mesh.faces.astype(np.int64)
    manifest = [{"name": p.name, "material": p.material, "role": p.role} for p in parts]
    np.savez_compressed(path, manifest=np.array(json.dumps(manifest)), **arrays)


def load_parts(path) -> list[Part]:
    with np.load(path) as data:
        manifest = json.loads(str(data["manifest"]))
        return [
            Part(m["name"], Mesh(data[f"v{i}"], data[f"f{i}"]), m["material"], m["role"])
            for i, m in enumerate(manifest)
        ]
