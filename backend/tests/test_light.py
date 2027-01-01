import pytest
from pydantic import ValidationError

from lumos.light import Light, lamp_channels, screen_color


def test_off_stays_off() -> None:
    assert Light(on=False).params() == {"state": False}
    assert Light(on=False, brightness=50, temp=3000).params() == {
        "dimming": 50, "temp": 3000, "state": False,
    }  # fmt: skip


def test_params() -> None:
    assert Light(color="#ff8000").params() == {
        "r": 255, "g": 56, "b": 0, "c": 0, "w": 0, "state": True,
    }  # fmt: skip
    assert Light(brightness=40).params() == {"dimming": 40, "state": True}
    assert Light(scene=5, speed=80).params() == {"sceneId": 5, "speed": 80, "state": True}
    assert Light().params() == {}


@pytest.mark.parametrize(
    "values",
    [
        {"color": "#ff0000", "temp": 3000},
        {"color": "#000000"},
        {"color": "red"},
        {"scene": 999},
        {"brightness": 5},
        {"temp": 10_000},
    ],
)
def test_invalid(values: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Light.model_validate(values)


def test_from_pilot() -> None:
    assert Light.from_pilot({"state": True, "sceneId": 11, "temp": 2700, "dimming": 32}) == Light(
        on=True, brightness=32, scene=11
    )
    pilot = {"state": False, "sceneId": 0, "r": 255, "g": 0, "b": 59, "c": 0, "w": 0, "dimming": 65}
    assert Light.from_pilot(pilot) == Light(
        on=False, brightness=65, color=screen_color(255, 0, 59), cold=0, warm=0
    )


def test_gamma() -> None:
    # Checked against a real lamp: unchanged levels made this orange look yellow.
    assert lamp_channels("#ff8000") == (255, 56, 0)
    # Too dark to survive rounding, but a lamp refuses black.
    assert lamp_channels("#080000") == (1, 0, 0)
    # Reading a lamp and writing it back must not drift.
    for level in range(256):
        again = lamp_channels(screen_color(level, 255, 0))[0]
        assert abs(again - level) <= 1
