"""Local wind-tunnel app: http://127.0.0.1:8765

.venv/bin/python -m app.server
Serves the page, the car model, and flow lines for each rear-wing option (solved on first request, then cached).
"""

import os

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_var, "2")

import functools  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import threading  # noqa: E402
import zipfile  # noqa: E402
from http import HTTPStatus  # noqa: E402
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer  # noqa: E402
from pathlib import Path  # noqa: E402
from urllib.parse import parse_qs, urlparse  # noqa: E402

import numpy as np  # noqa: E402

from app.api import BadRequest, pack_lines, parse_car, parse_wing  # noqa: E402
from carviz.palette import SPEED_STOPS, VELOCITY_RANGE  # noqa: E402
from carviz.wings import VARIANTS  # noqa: E402
from cars import catalog  # noqa: E402
from cfd.case import SI_RHO, SI_U  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "app" / "static"
ASSETS = ROOT / "build" / "app"
SOLVE_LOCK = threading.Lock()
LOCAL_NAMES = ("127.0.0.1", "localhost")
FOREIGN_SITES = {"cross-site", "same-site"}
UNREADABLE = (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile)
log = logging.getLogger("windtunnel")


def solve_into(cache: Path, car: str, name: str) -> None:
    from flow_build import packed, solve

    log.info("solving flow for %s, wing %s", car, name)
    lines, _, _ = solve(car, name)
    pts, spd, counts = packed(lines)
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_name(f"{cache.stem}.{os.getpid()}-{threading.get_ident()}.tmp.npz")
    np.savez_compressed(tmp, points=pts, speed=spd, counts=counts)
    os.replace(tmp, cache)


LINES = ("points", "speed", "counts")
CFD = LINES + ("downforce_n", "drag_n")


def cached_flow(cache: Path, keys: tuple[str, ...] = LINES, rebuildable: bool = True) -> dict | None:
    try:
        with np.load(cache) as data:
            return {key: data[key] for key in keys}
    except FileNotFoundError:
        return None
    except UNREADABLE:
        if not rebuildable:
            log.warning("%s is unreadable; showing the estimate instead", cache)
            return None
        log.warning("cache %s is unreadable, solving it again", cache)
        cache.unlink(missing_ok=True)
        return None


def flow_blob(car: str, name: str) -> bytes:
    cfd = cached_flow(ASSETS / car / f"cfd_{name}.npz", CFD, rebuildable=False)
    if cfd is not None:
        dynamic = SI_RHO * SI_U**2
        return pack_lines(cfd["points"], cfd["speed"], cfd["counts"], {
            "source": "cfd", "lift_area": float(cfd["downforce_n"]) / dynamic, "drag_area": float(cfd["drag_n"]) / dynamic})
    # shortcut: cache is keyed by car and wing only, delete build/app/*/flow_*.npz after changing the solver or a car
    cache = ASSETS / car / f"flow_{name}.npz"
    data = cached_flow(cache)
    if data is None:
        with SOLVE_LOCK:
            data = cached_flow(cache)
            if data is None:
                solve_into(cache, car, name)
                data = cached_flow(cache)
    return pack_lines(data["points"], data["speed"], data["counts"], {"source": "estimate", "lift_area": catalog.lift_area(car, name)})


def meta_json() -> dict:
    cars = [{"id": c.id, "name": c.name, "tag": c.tag} for c in catalog.CARS.values()]
    return {"cars": cars, "velocity": VELOCITY_RANGE, "stops": SPEED_STOPS, "variants": VARIANTS}


@functools.cache
def car_json(car: str) -> dict:
    return catalog.app_payload(car)


class AppServer(ThreadingHTTPServer):
    request_queue_size = 64
    daemon_threads = True


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC), **kwargs)

    def refusal(self) -> str | None:
        port = self.server.server_address[1]
        if self.headers.get("Host", "") not in {f"{name}:{port}" for name in LOCAL_NAMES}:
            return "this app only answers on 127.0.0.1"
        origin = self.headers.get("Origin")
        foreign = self.headers.get("Sec-Fetch-Site") in FOREIGN_SITES
        if self.path.startswith("/api/") and (foreign or (origin and origin not in {f"http://{n}:{port}" for n in LOCAL_NAMES})):
            return "this app only answers its own page"
        return None

    def do_HEAD(self) -> None:
        if reason := self.refusal():
            return self._send_json({"error": reason}, HTTPStatus.FORBIDDEN)
        return super().do_HEAD()

    def do_GET(self) -> None:
        if reason := self.refusal():
            return self._send_json({"error": reason}, HTTPStatus.FORBIDDEN)
        url = urlparse(self.path)
        query = parse_qs(url.query)
        try:
            if url.path == "/api/meta":
                return self._send_json(meta_json())
            if url.path == "/api/car":
                return self._send_json(car_json(parse_car(query)))
            if url.path == "/api/flow":
                return self._send(flow_blob(parse_car(query), parse_wing(query)), "application/octet-stream")
            if url.path == "/api/model":
                return self._send_model(catalog.CARS[parse_car(query)].model)
        except BadRequest as err:
            return self._send_json({"error": str(err)}, HTTPStatus.BAD_REQUEST)
        except (BrokenPipeError, ConnectionResetError):
            log.info("the page went away during %r", self.path)
            return None
        except Exception:
            log.exception("request failed: %r", self.path)
            return self._send_json({"error": "the server hit an error, see its log"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        return super().do_GET()

    def end_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def _send_json(self, data, status=HTTPStatus.OK) -> None:
        self._send(json.dumps(data).encode(), "application/json", status)

    def _send_model(self, path: Path) -> None:
        stat = path.stat()
        tag = f'"{stat.st_mtime_ns:x}-{stat.st_size:x}"'
        if self.headers.get("If-None-Match") == tag:
            self.send_response(HTTPStatus.NOT_MODIFIED)
            self.send_header("ETag", tag)
            self.end_headers()
            return
        self._send(path.read_bytes(), "model/gltf-binary", extra={"Cache-Control": "no-cache", "ETag": tag})

    def _send(self, body: bytes, kind: str, status=HTTPStatus.OK, extra: dict | None = None) -> None:
        self.send_response(status)
        headers = {"Content-Type": kind, "Content-Length": str(len(body)), "Cache-Control": "no-store", **(extra or {})}
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)


def main(port: int = 8765) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    os.nice(10)
    server = AppServer(("127.0.0.1", port), Handler)
    log.info("wind tunnel app on http://127.0.0.1:%d", port)
    server.serve_forever()


if __name__ == "__main__":
    main()
