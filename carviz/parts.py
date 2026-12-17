import numpy as np

from carviz.mesh import Mesh, merge, revolve
from carviz.primitives import sector_solid, spoke

AXIS_Z_TO_Y = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]])


def _on_side(m: Mesh, side: int) -> Mesh:
    return m if side > 0 else m.mirrored_y()


def tire_profile(radius: float, width: float, rim_radius: float, shoulder: float = 0.03) -> np.ndarray:
    """(r, axial) loop: bead on the rim, bulged sidewall, rounded shoulder, flat tread; mirrored."""
    h = width / 2
    t = np.linspace(0.0, 1.0, 10)[1:-1]
    r_side = rim_radius + 0.014 + (radius - shoulder - rim_radius - 0.014) * t
    sidewall = np.column_stack([r_side, h - 0.010 + 0.010 * np.sin(np.pi * t)])
    phi = np.linspace(np.pi / 2, 0.0, 8)
    arc = np.column_stack([radius - shoulder + shoulder * np.cos(phi), h - shoulder + shoulder * np.sin(phi)])
    bead = np.array([[rim_radius, h - 0.020], [rim_radius + 0.014, h - 0.010]])
    right = np.concatenate([bead, sidewall, arc])
    return np.concatenate([right, right[::-1] * np.array([1.0, -1.0])])


def tire(wheel, side: int, segments: int = 128) -> Mesh:
    profile = tire_profile(wheel.radius, wheel.width, wheel.rim_radius)
    m = revolve(profile, segments, closed=True).transformed(AXIS_Z_TO_Y)
    m = m.translated((wheel.x, wheel.outer_y - profile[:, 1].max(), wheel.z))
    return _on_side(m, side)


def arch_cutter(wheel, side: int, segments: int = 128) -> Mesh:
    y_in, y_out = wheel.outer_y - wheel.width - 0.06, 1.3
    profile = np.array([[0.0, y_in], [wheel.arch_radius, y_in], [wheel.arch_radius, y_out], [0.0, y_out]])
    m = revolve(profile, segments).transformed(AXIS_Z_TO_Y).translated((wheel.x, 0.0, wheel.z))
    return _on_side(m, side)


def _wheel_frame(m: Mesh, wheel, y_face: float, side: int) -> Mesh:
    return _on_side(m.translated((wheel.x, y_face, wheel.z)), side)


def _around_y(profile: np.ndarray, segments: int, closed: bool = True) -> Mesh:
    return revolve(profile, segments, closed=closed).transformed(AXIS_Z_TO_Y)


def rim(wheel, side: int, spokes: int = 5, segments: int = 128) -> dict[str, Mesh]:
    """Forged centre-lock wheel: dished twin spokes, barrel, hex nut, brake disc and caliper."""
    R, W = wheel.rim_radius, wheel.width - 0.02
    barrel = np.array([[R + 0.014, 0.0], [R + 0.014, -0.012], [R, -0.02], [R, -(W - 0.02)], [R + 0.012, -(W - 0.01)],
                       [R + 0.012, -W], [R - 0.01, -W], [R - 0.01, -0.045], [R - 0.03, -0.014], [R - 0.03, 0.0]])
    hub = np.array([[0.0, -0.095], [0.088, -0.095], [0.088, -0.066], [0.062, -0.05], [0.0, -0.05]])
    arms = []
    for k in range(spokes):
        base = 2 * np.pi * k / spokes + np.pi / 2
        for offset in (-0.12, 0.12):
            arms.append(spoke(0.07, R - 0.02, base + offset, depth_hub=-0.072, depth_rim=-0.016))
    wheel_body = merge(_around_y(barrel, segments), revolve(hub, 48).transformed(AXIS_Z_TO_Y), *arms)
    nut = revolve(np.array([[0.0, -0.06], [0.05, -0.06], [0.05, -0.028], [0.036, -0.016], [0.0, -0.016]]), 6)
    disc_r = 0.205 if wheel.radius < 0.355 else 0.195
    disc = _around_y(np.array([[0.11, -0.16], [disc_r, -0.16], [disc_r, -0.124], [0.11, -0.124]]), segments)
    caliper = sector_solid(disc_r - 0.065, disc_r + 0.024, -0.19, -0.098, 0.35, 1.3, n=20)
    y_face = wheel.outer_y - 0.014
    return {
        "rim": _wheel_frame(wheel_body, wheel, y_face, side),
        "nut": _wheel_frame(nut.transformed(AXIS_Z_TO_Y), wheel, y_face, side),
        "disc": _wheel_frame(disc, wheel, y_face, side),
        "caliper": _wheel_frame(caliper, wheel, y_face, side),
    }
