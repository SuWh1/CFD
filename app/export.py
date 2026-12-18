"""Static copy of the app for a file host such as Vercel.

.venv/bin/python -m app.export build/site
"""

import json
import shutil
import sys
from pathlib import Path

from app.server import STATIC, car_json, flow_blob, meta_json
from carviz.wings import VARIANTS
from cars import catalog

CAR = {"type": "query", "key": "car", "value": "(?<car>[a-z0-9-]+)"}
WING = {"type": "query", "key": "wing", "value": "(?<wing>[a-z0-9]+)"}
REWRITES = [
    {"source": "/api/meta", "destination": "/data/meta.json"},
    {"source": "/api/car", "has": [CAR], "destination": "/data/car/:car.json"},
    {"source": "/api/model", "has": [CAR], "destination": "/data/model/:car.glb"},
    {"source": "/api/flow", "has": [CAR, WING], "destination": "/data/flow/:car/:wing.bin"},
]


def put(path: Path, body: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)


def export(out: Path) -> None:
    shutil.copytree(STATIC, out, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".DS_Store"))
    data = out / "data"
    put(data / "meta.json", json.dumps(meta_json()).encode())
    for car, spec in catalog.CARS.items():
        put(data / "car" / f"{car}.json", json.dumps(car_json(car)).encode())
        put(data / "model" / f"{car}.glb", spec.model.read_bytes())
        for wing in VARIANTS:
            put(data / "flow" / car / f"{wing}.bin", flow_blob(car, wing))
    put(out / "vercel.json", json.dumps({"rewrites": REWRITES}, indent=2).encode())
    put(out / ".vercelignore", b".env*\n")  # vercel link writes a token to .env.local here


if __name__ == "__main__":
    export(Path(sys.argv[1] if len(sys.argv) > 1 else "build/site"))
