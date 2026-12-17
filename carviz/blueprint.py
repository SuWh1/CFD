import numpy as np
from scipy import ndimage


def load_gray(path: str) -> np.ndarray:
    from PIL import Image

    return np.asarray(Image.open(path).convert("L"), dtype=float) / 255.0


def silhouette(gray: np.ndarray, ink_below: float = 0.6, close_px: int = 1) -> np.ndarray:
    if gray.ndim != 2:
        raise ValueError(f"expected a 2D grayscale image, got shape {gray.shape}")
    ink = gray < ink_below
    if close_px > 0:
        ink = ndimage.binary_dilation(ink, iterations=close_px)
    labels, _ = ndimage.label(~ink)
    border = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    inside = ~np.isin(labels, border[border > 0])
    return ndimage.binary_erosion(inside, iterations=close_px) if close_px > 0 else inside


def column_extent(mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    rows = np.arange(mask.shape[0])[:, None]
    has = mask.any(axis=0)
    top = np.where(mask, rows, mask.shape[0]).min(axis=0).astype(float)
    bottom = np.where(mask, rows, -1).max(axis=0).astype(float)
    top[~has] = np.nan
    bottom[~has] = np.nan
    return top, bottom


def to_metres(
    x_px: np.ndarray, y_px: np.ndarray, origin_px: tuple[float, float], m_per_px: float
) -> tuple[np.ndarray, np.ndarray]:
    return (x_px - origin_px[0]) * m_per_px, (origin_px[1] - y_px) * m_per_px
