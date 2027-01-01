import pytest
from pydantic import ValidationError

from lumos.gradient import GradientSpec, Loop, Stop, frame

BLUE = Stop(color="#0000ff", brightness=20)
RED = Stop(color="#ff0000", brightness=100, seconds=100)


def spec(loop: Loop = Loop.NONE) -> GradientSpec:
    return GradientSpec(name="g", stops=[BLUE, RED], loop=loop)


def test_blue_to_red_passes_through_full_strength_purple() -> None:
    middle = frame(spec(), 50)
    assert (middle.color, middle.brightness) == ("#ff00ff", 60)


def test_ends_and_waiting() -> None:
    assert frame(spec(), -10).color == "#0000ff"
    assert frame(spec(), 100).color == frame(spec(), 1000).color == "#ff0000"


def test_loops() -> None:
    assert frame(spec(Loop.RESTART), 200).color == "#0000ff"
    assert frame(spec(Loop.PINGPONG), 100).color == "#ff0000"
    assert frame(spec(Loop.PINGPONG), 150) == frame(spec(Loop.PINGPONG), 50)
    assert frame(spec(Loop.PINGPONG), 200).color == "#0000ff"


def test_white_tones() -> None:
    warm_to_cool = GradientSpec(
        name="w",
        stops=[Stop(temp=2200), Stop(temp=6200, seconds=10), Stop(color="#ff0000", seconds=10)],
    )
    assert frame(warm_to_cool, 5).temp == 4200
    assert frame(warm_to_cool, 10).temp == 6200
    assert frame(warm_to_cool, 15).color is not None


def test_needs_time_and_one_tone() -> None:
    with pytest.raises(ValidationError):
        GradientSpec(name="g", stops=[BLUE, Stop(color="#ff0000")])
    with pytest.raises(ValidationError):
        Stop(color="#ff0000", temp=3000)
