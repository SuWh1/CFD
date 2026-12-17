"""Limits that pause or stop a render before it can freeze the laptop."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Limits:
    min_free_pct: int = 25
    max_rss_gb: float = 6.0
    pause_load: float = 25.0
    resume_load: float = 12.0


def parse_free_percent(text: str) -> int | None:
    match = re.search(r"memory free percentage:\s*(\d+)%", text)
    return int(match.group(1)) if match else None


def check(free_pct: int | None, rss_gb: float, limits: Limits, unknown_streak: int = 0) -> str | None:
    """Reason to stop for good: pausing does not give memory back."""
    if free_pct is None and unknown_streak >= 3:
        return "free memory could not be read 3 times in a row"
    if free_pct is not None and free_pct < limits.min_free_pct:
        return f"free memory down to {free_pct}% (limit {limits.min_free_pct}%)"
    if rss_gb > limits.max_rss_gb:
        return f"Blender using {rss_gb:.1f} GB (limit {limits.max_rss_gb} GB)"
    return None


def paused_next(paused: bool, load: float, limits: Limits) -> bool:
    if not paused and load > limits.pause_load:
        return True
    if paused and load < limits.resume_load:
        return False
    return paused
