from datetime import timedelta

import pytest
from fakes import FakeLamp

from lumos.db import utcnow
from lumos.errors import LampError
from lumos.gradient import Ending, GradientSpec, Stop
from lumos.lamps import Target
from lumos.light import Light
from lumos.runner import GradientRunner
from lumos.services import Services

ALL = Target(type="all")


def spec(ending: Ending = Ending.HOLD, wave: int = 0) -> GradientSpec:
    return GradientSpec(
        name="g",
        stops=[Stop(color="#0000ff"), Stop(color="#ff0000", seconds=100)],
        ending=ending,
        wave_seconds=wave,
    )


class Clock:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = utcnow()
        monkeypatch.setattr("lumos.runner.utcnow", lambda: self.now)

    async def advance(self, runner: GradientRunner, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)
        await runner.tick()


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    return Clock(monkeypatch)


async def start(services: Services, gradient: GradientSpec) -> None:
    await services.runner.start(1, gradient, await services.lamps.resolve(ALL))


async def test_runs_to_the_end_and_restores(
    services: Services, fakes: list[FakeLamp], clock: Clock
) -> None:
    await start(services, spec(Ending.RESTORE))
    assert fakes[0].pilot["b"] == 255
    await clock.advance(services.runner, 50)
    assert (fakes[0].pilot["r"], fakes[0].pilot["b"]) == (255, 255)
    await clock.advance(services.runner, 50)
    assert fakes[0].pilot["temp"] == 2700
    assert fakes[0].pilot["dimming"] == 50
    assert services.runner.runs() == []


async def test_wave(services: Services, fakes: list[FakeLamp], clock: Clock) -> None:
    await start(services, spec(wave=50))
    await clock.advance(services.runner, 100)
    assert (fakes[0].pilot["r"], fakes[0].pilot["b"]) == (255, 0)
    assert (fakes[1].pilot["r"], fakes[1].pilot["b"]) == (255, 255)
    await clock.advance(services.runner, 50)
    assert fakes[1].pilot["b"] == 0
    assert services.runner.runs() == []


async def test_change_from_elsewhere_releases_only_that_lamp(
    services: Services, fakes: list[FakeLamp], clock: Clock
) -> None:
    await start(services, spec())
    fakes[0].pilot = {"state": True, "sceneId": 0, "temp": 5000, "dimming": 100}
    await clock.advance(services.runner, 5)
    await clock.advance(services.runner, 1)
    assert fakes[0].pilot["temp"] == 5000
    assert list(services.runner.runs()[0].members) == [fakes[1].mac]


async def test_manual_change_takes_over(
    services: Services, fakes: list[FakeLamp], clock: Clock
) -> None:
    await start(services, spec(Ending.OFF))
    await services.runner.apply({fakes[0].mac: Light(color="#00ff00")})
    await clock.advance(services.runner, 100)
    assert fakes[0].pilot["g"] == 255
    assert fakes[0].pilot["state"] is True
    assert fakes[1].pilot["state"] is False


async def test_stop_applies_the_ending(
    services: Services, fakes: list[FakeLamp], clock: Clock
) -> None:
    await start(services, spec(Ending.OFF))
    await services.runner.stop(services.runner.runs()[0].id)
    assert [lamp.pilot["state"] for lamp in fakes] == [False, False]


async def test_survives_a_restart(services: Services, fakes: list[FakeLamp], clock: Clock) -> None:
    await start(services, spec(Ending.RESTORE))
    restarted = GradientRunner(services.database, services.lamps)
    await restarted.load()
    await clock.advance(restarted, 100)
    assert fakes[0].pilot["temp"] == 2700


async def test_no_lamp_answers(services: Services, fakes: list[FakeLamp]) -> None:
    for lamp in fakes:
        lamp.online = False
    with pytest.raises(LampError):
        await start(services, spec())


async def test_random_start(
    services: Services, fakes: list[FakeLamp], clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    places = iter([25.0, 75.0])
    monkeypatch.setattr("lumos.runner.random.uniform", lambda _low, _high: next(places))
    gradient = spec(wave=50)
    gradient.random_start = True
    await start(services, gradient)
    # Each lamp is already that far in, and the wave does not apply.
    first, second = (lamp.pilot["b"] for lamp in fakes)
    assert first > second
    await clock.advance(services.runner, 30)
    assert fakes[1].pilot["b"] == 0
    assert list(services.runner.runs()[0].members) == [fakes[0].mac]
    await clock.advance(services.runner, 50)
    assert services.runner.runs() == []
