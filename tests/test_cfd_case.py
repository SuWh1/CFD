import numpy as np
import pytest

from cfd import case as cfd_case

PORSCHE = (4.57, 2.03, 1.40)


def make(cells=32_000_000, **kw):
    return cfd_case.make_case("porsche-992-gt3rs", "gt3rs", PORSCHE, cells=cells, **kw)


def test_should_leave_room_ahead_behind_beside_and_above_the_car():
    c = make()
    length, width, height = PORSCHE
    x0, y0, z0 = c.origin
    x1, y1, z1 = (o + c.h * (n - 1) for o, n in zip(c.origin, c.shape))
    assert x0 <= -0.8 * length and x1 >= length + 1.8 * length
    assert y0 <= -1.75 * width and y1 >= 1.75 * width
    assert z0 == 0.0 and z1 >= 3.0 * height


def test_should_use_most_of_the_cell_budget_without_going_over():
    c = make(cells=2_000_000)
    assert 0.85 * 2_000_000 <= np.prod(c.shape) <= 2_000_000


def test_should_put_a_grid_node_on_the_centre_line_for_the_mirrored_car():
    c = make(cells=2_000_000)
    assert c.shape[1] % 2 == 1
    assert c.origin[1] + c.h * (c.shape[1] // 2) == pytest.approx(0.0, abs=1e-9)


def test_should_settle_the_flow_before_averaging_it():
    c = make(cells=2_000_000)
    dt = cfd_case.LBM_U * c.h / cfd_case.SI_U
    assert c.average_from * dt == pytest.approx(cfd_case.SETTLE_S, rel=0.01)
    assert c.steps * dt == pytest.approx(cfd_case.SETTLE_S + cfd_case.AVERAGE_S, rel=0.01)
    assert 0 < c.average_every < c.steps - c.average_from


def test_should_crop_the_saved_field_to_where_the_app_draws_lines():
    c = make(cells=2_000_000)
    (i0, i1), (j0, j1), (k0, k1) = c.crop
    x = lambda i: c.origin[0] + c.h * i
    assert 0 <= i0 < i1 <= c.shape[0] and 0 <= j0 < j1 <= c.shape[1] and k0 == 0 < k1 <= c.shape[2]
    assert x(i0) <= -1.2 and x(i1 - 1) >= PORSCHE[0] + 6.0


def test_should_write_the_solid_in_the_order_fluidx3d_reads_it(tmp_path):
    c = cfd_case.Case("car", "gt3rs", 0.1, (0.0, -0.1, 0.0), (3, 3, 2), 10, 5, 1, ((0, 3), (0, 3), (0, 2)))
    solid = np.zeros(c.shape, bool)
    solid[2, 1, 1] = True
    cfd_case.write_case(tmp_path, c, solid)
    raw = (tmp_path / "solid.bin").read_bytes()
    assert len(raw) == 18 and raw.index(1) == 2 + (1 + 1 * 3) * 3


def test_should_write_every_setting_the_solver_reads(tmp_path):
    c = make(cells=2_000_000)
    cfd_case.write_case(tmp_path, c, np.zeros(c.shape, bool))
    values = dict(line.split() for line in (tmp_path / "case.txt").read_text().splitlines())
    assert {k: float(values[k]) for k in ("nx", "ny", "nz", "steps")} == dict(zip(("nx", "ny", "nz"), map(float, c.shape))) | {"steps": float(c.steps)}
    assert float(values["h"]) == pytest.approx(c.h) and float(values["lbm_u"]) == cfd_case.LBM_U
    assert float(values["crop_x1"]) == c.crop[0][1]


def test_should_refuse_a_solid_that_does_not_fit_the_grid(tmp_path):
    with pytest.raises(ValueError):
        cfd_case.write_case(tmp_path, make(cells=2_000_000), np.zeros((2, 2, 2), bool))


def test_should_read_the_averaged_flow_as_speed_relative_to_the_inlet(tmp_path):
    c = cfd_case.Case("car", "gt3rs", 0.1, (0.0, -0.1, 0.0), (4, 3, 2), 10, 5, 1, ((1, 3), (0, 3), (0, 2)))
    mean = np.zeros((2, 3, 2, 3), np.float32)
    mean[..., 0] = cfd_case.LBM_U
    mean[1, 2, 1] = (0.0, 0.0, 0.5 * cfd_case.LBM_U)
    mean.transpose(2, 1, 0, 3).astype("<f4").tofile(tmp_path / "u_mean.bin")
    field = cfd_case.read_field(tmp_path, c)
    assert field.shape == (2, 3, 2, 3)
    assert field[0, 0, 0] == pytest.approx((1.0, 0.0, 0.0))
    assert field[1, 2, 1] == pytest.approx((0.0, 0.0, 0.5))


def test_should_report_downforce_and_drag_from_the_averaging_window(tmp_path):
    c = cfd_case.Case("car", "gt3rs", 0.1, (0.0, -0.1, 0.0), (4, 3, 2), 100, 50, 10, ((0, 4), (0, 3), (0, 2)))
    (tmp_path / "forces.txt").write_text("10 900 1 500\n50 400 0 -1000\n100 600 0 -3000\n")
    forces = cfd_case.read_forces(tmp_path, c)
    assert forces == pytest.approx({"drag_n": 500.0, "downforce_n": 2000.0, "samples": 2})

