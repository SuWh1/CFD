import pytest

from carviz.guard import Limits, check, parse_free_percent, paused_next

LIMITS = Limits(min_free_pct=25, max_rss_gb=6.0, pause_load=25.0, resume_load=12.0)


def test_should_read_free_memory_percentage():
    assert parse_free_percent("The system has 17179869184 (4194304 pages)\nSystem-wide memory free percentage: 68%\n") == 68


def test_should_return_none_when_memory_line_is_missing():
    assert parse_free_percent("garbage") is None


def test_should_allow_a_healthy_laptop():
    assert check(free_pct=60, rss_gb=2.0, limits=LIMITS) is None


@pytest.mark.parametrize("free_pct,rss_gb,word", [(20, 2.0, "memory"), (60, 7.5, "Blender")])
def test_should_stop_when_memory_runs_short(free_pct, rss_gb, word):
    reason = check(free_pct=free_pct, rss_gb=rss_gb, limits=LIMITS)
    assert reason is not None and word in reason


def test_should_not_stop_on_a_single_unreadable_memory_check():
    assert check(free_pct=None, rss_gb=1.0, limits=LIMITS, unknown_streak=1) is None


def test_should_stop_when_memory_cannot_be_read_three_times_running():
    reason = check(free_pct=None, rss_gb=1.0, limits=LIMITS, unknown_streak=3)
    assert reason is not None and "memory" in reason


def test_should_pause_when_the_laptop_gets_busy():
    assert paused_next(paused=False, load=30.0, limits=LIMITS) is True


def test_should_stay_paused_until_load_drops_well_below_the_limit():
    assert paused_next(paused=True, load=18.0, limits=LIMITS) is True
    assert paused_next(paused=True, load=10.0, limits=LIMITS) is False


def test_should_keep_running_under_normal_load():
    assert paused_next(paused=False, load=8.0, limits=LIMITS) is False
