import pytest
from pydantic import ValidationError

from lumos.light import Light


def test_off_stays_off() -> None:
    assert Light(on=False).params() == {"state": False}
    assert Light(on=False, brightness=50, temp=3000).params() == {
        "dimming": 50, "temp": 3000, "state": False,
    }  # fmt: skip


def test_params() -> None:
    assert Light(color="#0a141e").params() == {
        "r": 10, "g": 20, "b": 30, "c": 0, "w": 0, "state": True,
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
        on=False, brightness=65, color="#ff003b", cold=0, warm=0
    )
