"""Rear-wing options the app can swap, and the circulation each one carries."""

from dataclasses import replace

from carviz.assembly import WingSpec

BASE_GAMMA = 0.23
ZERO_LIFT_DEG = -4.0
VARIANTS = {"gt3rs": 0.0, "high": 6.0, "low": -5.0}


def wing_variant(base: WingSpec, name: str) -> WingSpec:
    if name not in VARIANTS:
        raise ValueError(f"unknown wing '{name}', choose one of {sorted(VARIANTS)}")
    return replace(base, pitch_deg=base.pitch_deg + VARIANTS[name])


def wing_gamma(spec: WingSpec, base: WingSpec) -> float:
    """Thin-aerofoil scaling: circulation grows with angle above the zero-lift angle."""
    return BASE_GAMMA * (spec.pitch_deg - ZERO_LIFT_DEG) / (base.pitch_deg - ZERO_LIFT_DEG)
