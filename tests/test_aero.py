import numpy as np
import pytest

from carviz.aero import WakeSpec, horseshoe_velocity, wake_porosity
from carviz.flow import Grid


def test_should_induce_upwash_behind_a_downforce_wing():
    v = horseshoe_velocity(np.array([[0.6, 0.0, 1.0]]), x_qc=0.0, z=1.0, span=1.6, gamma=0.25, core=0.05)
    assert v[0, 2] > 0


def test_should_spin_tip_vortices_in_opposite_directions():
    left = horseshoe_velocity(np.array([[2.0, 0.8, 1.1]]), x_qc=0.0, z=1.0, span=1.6, gamma=0.25, core=0.05)
    right = horseshoe_velocity(np.array([[2.0, -0.8, 1.1]]), x_qc=0.0, z=1.0, span=1.6, gamma=0.25, core=0.05)
    assert left[0, 1] == pytest.approx(-right[0, 1], rel=1e-9)
    assert left[0, 1] != 0


def test_should_slow_flow_only_inside_the_wake():
    grid = Grid(origin=(0.0, 0.0, 0.0), h=0.1, shape=(80, 20, 20))
    spec = WakeSpec(x0=2.0, half_width=0.8, z_centre=0.5, half_height=0.6, k_min=0.2, decay=3.0, growth=0.1)
    k = wake_porosity(grid, spec)
    behind = tuple(grid.index(np.array([[2.5, 0.0, 0.5]]))[0])
    ahead = tuple(grid.index(np.array([[1.0, 0.0, 0.5]]))[0])
    above = tuple(grid.index(np.array([[2.5, 0.0, 1.8]]))[0])
    assert k[behind] < 0.4
    assert k[ahead] == pytest.approx(1.0)
    assert k[above] == pytest.approx(1.0, abs=1e-3)
