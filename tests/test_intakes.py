import numpy as np
import pytest

from carviz.mesh import edge_use_counts, signed_volume
from carviz.primitives import prism_x


def test_should_extrude_yz_outline_along_x_into_closed_cutter():
    square = np.array([[0.0, 0.0], [0.2, 0.0], [0.2, 0.1], [0.0, 0.1]])
    m = prism_x(square, x0=-0.1, x1=0.3)
    assert set(edge_use_counts(m.faces).values()) == {2}
    assert signed_volume(m.verts, m.faces) == pytest.approx(0.2 * 0.1 * 0.4)
    assert m.verts[:, 0].min() == pytest.approx(-0.1)
    assert m.verts[:, 1].max() == pytest.approx(0.2)
