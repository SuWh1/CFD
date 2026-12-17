import numpy as np
import pytest

from app.server import cached_flow
from carviz.export import Part
from carviz.primitives import extrude_polygon
from cfd.case import LBM_U, make_case
from cfd.run import pending, run_all, save_result, solve_case

DIMS = (1.0, 0.5, 0.4)
BOX = [Part("body", extrude_polygon(np.array([[0.0, -0.25], [1.0, -0.25], [1.0, 0.25], [0.0, 0.25]]), 0.08, 0.4), "paint")]


def even_air(case):
    def run(folder):
        (x0, x1), (y0, y1), (z0, z1) = case.crop
        u = np.zeros((z1 - z0, y1 - y0, x1 - x0, 3), "<f4")
        u[..., 0] = LBM_U
        u.tofile(folder / "u_mean.bin")
        steps = range(case.average_every, case.steps + 1, case.average_every)
        (folder / "forces.txt").write_text("".join(f"{t} 40.0 0.0 -25.0\n" for t in steps))
        return 12.5

    return run


def test_should_turn_a_solver_run_into_app_lines_and_forces(tmp_path):
    case = make_case("box", "gt3rs", DIMS, cells=200_000)
    result = solve_case(tmp_path, case, BOX, DIMS, run=even_air(case))
    assert result["counts"].sum() == len(result["points"]) == len(result["speed"]) > 0
    assert result["speed"] == pytest.approx(1.0, abs=1e-3)
    assert result["drag_n"] == pytest.approx(40.0) and result["downforce_n"] == pytest.approx(25.0)
    assert result["seconds"] == 12.5 and result["cells"] == np.prod(case.shape)


def test_should_save_a_result_the_app_cache_reads_without_leftovers(tmp_path):
    path = tmp_path / "car" / "cfd_gt3rs.npz"
    lines = {"points": np.zeros((3, 3), np.float32), "speed": np.ones(3, np.float32), "counts": np.array([3])}
    save_result(path, {**lines, "drag_n": 40.0, "downforce_n": 25.0})
    assert cached_flow(path)["counts"].tolist() == [3]
    assert [p.name for p in path.parent.iterdir()] == ["cfd_gt3rs.npz"]


def test_should_list_only_the_car_and_wing_pairs_without_a_cfd_result(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "cfd_low.npz").write_bytes(b"done")
    (tmp_path / "a" / "flow_high.npz").write_bytes(b"estimate only")
    assert pending(tmp_path, ["a", "b"], ["low", "high"]) == [("a", "high"), ("b", "low"), ("b", "high")]


def test_should_keep_solving_the_rest_when_one_case_blows_up():
    solved = []

    def solve(car, wing):
        if wing == "high":
            raise RuntimeError("the flow blew up by step 460")
        if car == "b":
            raise ValueError("u_mean.bin does not match the grid")
        solved.append((car, wing))

    failed = run_all([("a", "low"), ("a", "high"), ("b", "low"), ("c", "low")], solve)
    assert solved == [("a", "low"), ("c", "low")]
    assert failed == [("a", "high", "the flow blew up by step 460"), ("b", "low", "u_mean.bin does not match the grid")]
