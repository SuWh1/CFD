import json
import re
from pathlib import Path

import pytest

from app.export import REWRITES, export
from app.server import car_json, flow_blob
from carviz.wings import VARIANTS
from cars import catalog


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("site")
    export(out)
    return out


def served(site: Path, path: str, query: dict[str, str]) -> Path:
    for rule in REWRITES:
        if rule["source"] != path:
            continue
        found = {}
        for cond in rule.get("has", []):
            match = re.fullmatch(cond["value"].replace("(?<", "(?P<"), query.get(cond["key"], ""))
            if match is None:
                break
            found.update(match.groupdict())
        else:
            return site / re.sub(r":(\w+)", lambda m: found[m.group(1)], rule["destination"]).lstrip("/")
    raise AssertionError(f"no rewrite for {path} {query}")


def test_should_serve_every_request_the_page_makes(site):
    asks = [("/api/meta", {})]
    for car in catalog.CARS:
        asks += [("/api/car", {"car": car}), ("/api/model", {"car": car})]
        asks += [("/api/flow", {"car": car, "wing": wing}) for wing in VARIANTS]
    missing = [ask for ask in asks if not served(site, *ask).is_file()]
    assert missing == []


def test_should_write_the_same_flow_and_car_data_as_the_local_server(site):
    car = "porsche-992-gt3rs"
    assert served(site, "/api/flow", {"car": car, "wing": "high"}).read_bytes() == flow_blob(car, "high")
    assert json.loads(served(site, "/api/car", {"car": car}).read_text()) == json.loads(json.dumps(car_json(car)))


def test_should_ship_the_page_and_its_rewrites(site):
    assert (site / "index.html").is_file()
    assert json.loads((site / "vercel.json").read_text())["rewrites"] == REWRITES
    assert ".env*" in (site / ".vercelignore").read_text().split()


def test_should_not_serve_an_unknown_car(site):
    with pytest.raises(AssertionError):
        served(site, "/api/car", {"car": "../../etc"})
