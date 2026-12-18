from dataclasses import asdict

import numpy as np
import pytest

from carviz.export import Part
from carviz.gltf import read_glb
from carviz.mesh import Mesh, merge
from carviz.primitives import extrude_polygon, sector_solid
from cars import catalog

CARS = list(catalog.CARS)
pytestmark = pytest.mark.skipif(
    not all(catalog.CARS[c].model.exists() for c in CARS), reason="car models not downloaded"
)


def verts(parts):
    return np.concatenate([p.mesh.verts for p in parts])


@pytest.mark.parametrize("car", CARS)
def test_should_put_every_car_nose_at_x0_on_the_ground_and_centred(car):
    v = verts(catalog.parts(car))
    assert v[:, 0].min() == pytest.approx(0.0, abs=0.01)
    assert v[:, 2].min() == pytest.approx(0.0, abs=0.01)
    assert abs(v[:, 1].min() + v[:, 1].max()) < 0.01
    assert 4.3 < v[:, 0].max() < 5.6


@pytest.mark.parametrize("car", CARS)
def test_should_find_a_rear_wing_at_the_tail(car):
    length = verts(catalog.parts(car))[:, 0].max()
    wing = catalog.wing_spec(car)
    assert wing.le_x > 0.8 * length
    assert wing.span > 0.8


@pytest.mark.parametrize("car", CARS)
def test_should_lift_the_trailing_edge_for_a_steeper_wing(car):
    def trailing_edge_z(name):
        v = verts([p for p in catalog.parts(car, name) if p.material == "wing"])
        return v[v[:, 0] > v[:, 0].max() - 0.03, 2].mean()

    assert trailing_edge_z("high") > trailing_edge_z("gt3rs") > trailing_edge_z("low")


def test_should_give_more_lift_to_a_steeper_wing():
    car = CARS[0]
    assert catalog.lift_area(car, "high") > catalog.lift_area(car, "gt3rs") > catalog.lift_area(car, "low") > 0


def test_should_refuse_an_unknown_car_or_wing():
    with pytest.raises(ValueError):
        catalog.parts("delorean")
    with pytest.raises(ValueError):
        catalog.parts(CARS[0], "rocket")


def test_should_sort_porsche_parts_into_studio_materials():
    mats = {p.name: p.material for p in catalog.parts("porsche-992-gt3rs")}
    assert mats["TwiXeR_992_gt3rs_door_L_TwiXeR_992_carPaint.003_0"] == "paint"
    assert mats["Object_4.003_Scene_-_Root.002_0"] == "tire"
    assert mats["TwiXeR_992_body_gt3rs_TwiXeR_992_blackGlass.001_0"] == "window"


def test_should_sort_material_names_into_studio_materials():
    assert catalog.by_material_name((), "tread_medium.007") == "tire"
    assert catalog.by_material_name((), "amgMercedesAMG_GT3_2020_CallipersCalliperA_Zone_Material1") == "caliper"
    assert catalog.by_material_name((), "amgMercedesAMG_GT3_2020Window_Material1") == "window"
    assert catalog.by_material_name((), "mercedes_paint2.007") == "paint"
    assert catalog.by_material_name((), "mercedes_carbon3.007") == "carbon"


@pytest.mark.parametrize("car", CARS)
def test_should_give_the_app_a_matrix_that_places_the_raw_model_like_the_parts(car):
    payload = catalog.app_payload(car)
    m = np.array(payload["matrix"]).reshape(4, 4)
    ride = payload["ride"]
    moving = {tuple(k) for k in ride["parts"]} if ride else set()
    placed = [p.verts @ m[:3, :3].T + m[:3, 3] for p in read_glb(catalog.CARS[car].model)]
    placed = [catalog.ride_point(v, ride) if (p.mesh, p.index) in moving else v
              for p, v in zip(read_glb(catalog.CARS[car].model), placed)]
    for mesh, index, ids, points in ride["nudges"] if ride else []:
        k = next(i for i, p in enumerate(read_glb(catalog.CARS[car].model)) if (p.mesh, p.index) == (mesh, index))
        placed[k][ids] = points
    np.testing.assert_allclose(np.concatenate(placed).min(0), verts(catalog.parts(car)).min(0), atol=1e-6)
    assert sum(len(t) for _, _, t in payload["wing"]["triangles"]) > 50


PORSCHE = "porsche-992-gt3rs"


def test_should_stand_the_porsche_on_its_real_tyres():
    front, _, rear, _ = catalog.wheels(PORSCHE)
    assert front.radius == pytest.approx(0.3504, abs=0.002)
    assert rear.radius == pytest.approx(0.3672, abs=0.002)
    assert all(w.z - w.radius == pytest.approx(0.0, abs=0.002) for w in catalog.wheels(PORSCHE))


def body_verts(car):
    return verts([p for p in catalog.parts(car) if p.material not in ("tire", "rim", "disc", "caliper")])


def test_should_set_the_porsche_floor_to_its_real_ground_clearance():
    front, _, rear, _ = catalog.wheels(PORSCHE)
    v = body_verts(PORSCHE)
    between = v[(v[:, 0] > front.x + front.radius) & (v[:, 0] < rear.x - rear.radius)]
    assert between[:, 2].min() == pytest.approx(0.100, abs=0.003)


def test_should_keep_the_porsche_tyres_clear_of_the_body():
    v = body_verts(PORSCHE)
    for w in catalog.wheels(PORSCHE):
        tread = (v[:, 1] > w.y0) & (v[:, 1] < w.y1)
        r = np.hypot(v[:, 0] - w.x, v[:, 2] - w.z)
        assert not np.any(tread & (r > w.tyre) & (r < w.radius)), f"body inside the tyre at x {w.x:.2f}, y {w.y0:.2f}"


def test_should_move_wheel_points_with_their_own_corner():
    ride = {"drop": 0.1, "parts": [], "corners": [
        {"from": [1.0, -0.8, 0.3], "to": [1.0, -0.8, 0.35], "scale": 0.9},
        {"from": [3.5, -0.8, 0.3], "to": [3.5, -0.8, 0.37], "scale": 0.95},
    ]}
    out = catalog.ride_point(np.array([[1.0, -0.8, -0.1], [3.6, -0.7, 0.3]]), ride)
    np.testing.assert_allclose(out, [[1.0, -0.8, 0.35 - 0.9 * 0.4], [3.5 + 0.095, -0.8 + 0.095, 0.37]])


def rear_wing_kg_at_200(car):
    return 1.225 * (200 / 3.6) ** 2 * catalog.lift_area(car, "gt3rs") / 9.81


def test_should_estimate_rear_wing_downforce_near_published_figures():
    assert 130 < rear_wing_kg_at_200("porsche-992-gt3rs") < 230
    assert 170 < rear_wing_kg_at_200("amg-gt-black-series-2021") < 220
    assert 250 < rear_wing_kg_at_200("mercedes-w17-2026") < 350


@pytest.mark.parametrize("car", CARS)
def test_should_use_the_same_circulation_for_the_flow_and_the_readout(car):
    assert catalog.wing_circulation(car, "high") * catalog.wing_spec(car).span == pytest.approx(catalog.lift_area(car, "high"))


def block(x, y, r=0.35, width=0.3, material="tire"):
    square = np.array([[x - r, y - width / 2], [x + r, y - width / 2], [x + r, y + width / 2], [x - r, y + width / 2]])
    return Part(f"wheel_{x}_{y}", extrude_polygon(square, 0.0, 2 * r), material)


FOUR = [(1.0, -0.8), (1.0, 0.8), (3.5, -0.8), (3.5, 0.8)]


def test_should_find_four_wheels_from_separate_tyre_parts():
    body = Part("body", extrude_polygon(np.array([[0.0, -0.9], [4.5, -0.9], [4.5, 0.9], [0.0, 0.9]]), 0.2, 1.2), "paint")
    found = catalog.find_wheels([body] + [block(x, y) for x, y in FOUR])
    assert np.array([(w.x, w.y0, w.y1) for w in found]) == pytest.approx(np.array([(x, y - 0.15, y + 0.15) for x, y in FOUR]))
    assert all(w.z == pytest.approx(0.35) and w.radius == pytest.approx(0.35) for w in found)


def test_should_split_one_mesh_holding_all_four_wheels():
    merged = Part("all_wheels", merge(*(block(x, y, material="rim").mesh for x, y in FOUR)), "rim")
    found = catalog.find_wheels([merged])
    assert np.array([(w.x, w.y0) for w in found]) == pytest.approx(np.array([(x, y - 0.15) for x, y in FOUR]))


def ring(x, y, r0, r1, width=0.3):
    shape = sector_solid(r0, r1, y - width / 2, y + width / 2, 0.0, 2 * np.pi, n=36)
    return Mesh(shape.verts + np.array([x, 0.0, 0.35]), shape.faces)


def test_should_start_the_tyre_where_the_rim_ends_when_one_mesh_holds_both():
    wheels = [Part(f"wheel_{x}_{y}", merge(ring(x, y, 0.03, 0.22), ring(x, y, 0.24, 0.35)), "rim") for x, y in FOUR]
    assert [w.tyre for w in catalog.find_wheels(wheels)] == pytest.approx([0.22] * 4, abs=0.01)


def test_should_start_the_tyre_at_the_rim_edge_when_tyres_are_their_own_parts():
    parts = [Part(f"{m}_{x}_{y}", ring(x, y, r0, r1), m) for x, y in FOUR for m, r0, r1 in (("rim", 0.03, 0.25), ("tire", 0.25, 0.35))]
    assert [w.tyre for w in catalog.find_wheels(parts)] == pytest.approx([0.25] * 4, abs=0.01)


def test_should_find_no_wheels_without_tyre_or_rim_parts():
    assert catalog.find_wheels([block(1.0, 0.8, material="paint")]) == []


@pytest.mark.parametrize("car", CARS)
def test_should_find_four_wheels_standing_on_the_ground_on_every_car(car):
    found = catalog.wheels(car)
    assert len(found) == 4
    assert all(0.3 < w.radius < 0.45 and w.z - w.radius < 0.03 for w in found)
    assert found[0].x == pytest.approx(found[1].x) and found[2].x - found[0].x > 2.2
    assert catalog.app_payload(car)["wheels"] == [asdict(w) for w in found]


def test_should_credit_every_model_as_assets_md_does():
    rows = (catalog.ROOT / "ASSETS.md").read_text().splitlines()
    for car in catalog.CARS:
        row = next(r for r in rows if f"reference/{car}/model.glb" in r)
        credit = catalog.app_payload(car)["credit"]
        assert credit["author"] in row and credit["licence"] in row and credit["url"] in row
