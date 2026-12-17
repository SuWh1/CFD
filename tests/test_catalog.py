import numpy as np
import pytest

from carviz.gltf import read_glb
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
    raw = read_glb(catalog.CARS[car].model)
    placed = np.concatenate([p.verts for p in raw]) @ m[:3, :3].T + m[:3, 3]
    v = verts(catalog.parts(car))
    np.testing.assert_allclose(placed.min(0), v.min(0), atol=1e-6)
    assert sum(len(t) for _, _, t in payload["wing"]["triangles"]) > 50


def rear_wing_kg_at_200(car):
    return 1.225 * (200 / 3.6) ** 2 * catalog.lift_area(car, "gt3rs") / 9.81


def test_should_estimate_rear_wing_downforce_near_published_figures():
    assert 130 < rear_wing_kg_at_200("porsche-992-gt3rs") < 230
    assert 170 < rear_wing_kg_at_200("amg-gt-black-series-2021") < 220
    assert 250 < rear_wing_kg_at_200("mercedes-w17-2026") < 350


@pytest.mark.parametrize("car", CARS)
def test_should_use_the_same_circulation_for_the_flow_and_the_readout(car):
    assert catalog.wing_circulation(car, "high") * catalog.wing_spec(car).span == pytest.approx(catalog.lift_area(car, "high"))
