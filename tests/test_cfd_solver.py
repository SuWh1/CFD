import numpy as np
import pytest

from carviz.export import Part
from carviz.primitives import extrude_polygon
from cfd import solver
from cfd.case import make_case, read_field, read_forces, write_case
from cfd.solid import lattice_solid

DEFINES = """#define D3Q19 // velocity set
#define FP16S // compress DDFs
#define BENCHMARK // run benchmark instead
//#define FORCE_FIELD // forces on solids
//#define EQUILIBRIUM_BOUNDARIES // inflow/outflow
//#define MOVING_BOUNDARIES // moving solids
//#define SUBGRID // LES model
//#define GRAPHICS // render frames
"""


def test_should_switch_fluidx3d_from_its_benchmark_to_the_wind_tunnel():
    text = solver.configure_defines(DEFINES)
    lines = text.splitlines()
    assert "//#define BENCHMARK // run benchmark instead" in lines
    for name in ("FP16S", "FORCE_FIELD", "EQUILIBRIUM_BOUNDARIES", "MOVING_BOUNDARIES", "SUBGRID"):
        assert any(line.startswith(f"#define {name} ") for line in lines), name
    assert "//#define GRAPHICS // render frames" in lines


def test_should_leave_already_configured_defines_as_they_are():
    once = solver.configure_defines(DEFINES)
    assert solver.configure_defines(once) == once


def test_should_fail_loudly_when_fluidx3d_renames_a_setting_it_needs():
    with pytest.raises(ValueError, match="SUBGRID"):
        solver.configure_defines(DEFINES.replace("SUBGRID", "LES_MODEL"))


@pytest.mark.skipif(not solver.BINARY.exists(), reason="wind-tunnel solver not built (python -m cfd.solver)")
def test_should_solve_the_air_around_a_box_and_slow_it_behind_the_box(tmp_path):
    dims = (1.0, 0.5, 0.4)
    square = np.array([[0.0, -0.25], [1.0, -0.25], [1.0, 0.25], [0.0, 0.25]])
    case = make_case("box", "gt3rs", dims, cells=400_000, settle_s=0.06, average_s=0.03)
    write_case(tmp_path, case, lattice_solid(case, [Part("body", extrude_polygon(square, 0.08, 0.4), "paint")], dims))
    solver.run_solver(tmp_path, timeout_s=300)
    field = read_field(tmp_path, case)
    at = lambda x, y, z: field[tuple(round((p - o) / case.h) - lo for p, o, (lo, _) in zip((x, y, z), case.origin, case.crop))]
    assert at(-1.0, 0.0, 1.0)[0] == pytest.approx(1.0, abs=0.1)
    assert at(1.15, 0.0, 0.25)[0] < 0.6
    assert at(0.5, 0.0, 0.7)[0] > 1.1
    assert at(0.5, 0.0, 0.48)[0] < 0.0  # air separates at the box's sharp front edge and runs back along the roof
    forces = read_forces(tmp_path, case)
    assert forces["drag_n"] > 0 and forces["samples"] > 5



def box_on_road(tmp_path, gap_cells):
    dims = (1.0, 0.5, 0.4)
    case = make_case("box", "gt3rs", dims, cells=400_000, settle_s=0.06, average_s=0.03)
    x, y, z = (case.origin[d] + case.h * np.arange(case.shape[d]) for d in range(3))
    X, Y, Z = np.meshgrid(x, y, z, indexing="ij")
    solid = (X >= 0) & (X <= 1.0) & (np.abs(Y) <= 0.25) & (Z >= gap_cells * case.h) & (Z <= 0.4)
    solid[:, :, 0] = False
    folder = tmp_path / f"gap{gap_cells}"
    write_case(folder, case, solid)
    solver.run_solver(folder, timeout_s=300)
    return read_forces(folder, case)


@pytest.mark.skipif(not solver.BINARY.exists(), reason="wind-tunnel solver not built (python -m cfd.solver)")
def test_should_not_add_fake_drag_where_a_body_rests_on_the_moving_road(tmp_path):
    resting, lifted = box_on_road(tmp_path, 1), box_on_road(tmp_path, 2)
    assert resting["drag_n"] < 1.3 * lifted["drag_n"]
