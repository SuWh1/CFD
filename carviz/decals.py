"""Paint masks drawn in blueprint pixels, projected onto the car in the shader.

Each view image is RGB: red = glass, green = black trim and openings, blue = panel gaps.
"""

from dataclasses import dataclass

import numpy as np

CHANNELS = {"glass": 0, "trim": 1, "gap": 2}


@dataclass(frozen=True)
class Shape:
    layer: str
    points: list
    width: float = 0.0
    closed: bool = True


@dataclass(frozen=True)
class ViewMap:
    box: tuple[float, float, float, float]
    scale: int = 4

    @property
    def size(self) -> tuple[int, int]:
        x0, y0, x1, y1 = self.box
        return int((x1 - x0) * self.scale), int((y1 - y0) * self.scale)

    def uv_affine(self, px_per_m: float, px_origin: float, sign: float, axis: str) -> tuple[float, float]:
        """(a, b) so that texture coordinate = a * metres + b, for px = px_origin + sign * px_per_m * metres.

        Image rows grow downwards but texture v grows upwards, hence the flip on v."""
        x0, y0, x1, y1 = self.box
        lo, span = (x0, x1 - x0) if axis == "u" else (y0, y1 - y0)
        a, b = sign * px_per_m / span, (px_origin - lo) / span
        return (a, b) if axis == "u" else (-a, 1.0 - b)


def mirrored(shape: Shape, centre: float, axis: int) -> Shape:
    pts = [tuple(2 * centre - p[i] if i == axis else p[i] for i in range(2)) for p in shape.points]
    return Shape(shape.layer, pts, shape.width, shape.closed)


def render_mask(view: ViewMap, shapes: list[Shape], blur: float = 0.8) -> np.ndarray:
    from PIL import Image, ImageDraw, ImageFilter

    w, h = view.size
    x0, y0 = view.box[:2]
    layers = {name: Image.new("L", (w, h), 0) for name in CHANNELS}
    for s in shapes:
        pts = [((x - x0) * view.scale, (y - y0) * view.scale) for x, y in s.points]
        draw = ImageDraw.Draw(layers[s.layer])
        if s.closed and s.width == 0:
            draw.polygon(pts, fill=255)
        else:
            draw.line(pts + (pts[:1] if s.closed else []), fill=255, width=max(1, round(s.width * view.scale)), joint="curve")
    if blur > 0:
        layers = {k: v.filter(ImageFilter.GaussianBlur(blur)) for k, v in layers.items()}
    return np.stack([np.asarray(layers[k], dtype=float) / 255.0 for k in CHANNELS], axis=-1)
