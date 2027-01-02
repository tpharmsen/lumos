"""Slow colour changes: the gradient definition and its value at a moment in time."""

import math
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from lumos.light import Brightness, HexColor, Light, Temperature, to_hex, to_rgb


class Loop(StrEnum):
    NONE = "none"
    RESTART = "restart"
    PINGPONG = "pingpong"


class Ending(StrEnum):
    HOLD = "hold"
    OFF = "off"
    RESTORE = "restore"


class Stop(BaseModel):
    model_config = ConfigDict(extra="forbid")

    color: HexColor | None = None
    temp: Temperature | None = None
    brightness: Brightness = 100
    # Time taken to change from the previous stop to this one. Unused for the first.
    seconds: int = Field(default=0, ge=0, le=24 * 60 * 60)

    @model_validator(mode="after")
    def _one_tone(self) -> Self:
        if (self.color is None) == (self.temp is None):
            raise ValueError("Each step needs either a colour or a white temperature")
        if self.color == "#000000":
            raise ValueError("A lamp cannot show black")
        return self


class GradientSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    stops: list[Stop] = Field(min_length=2, max_length=30)
    loop: Loop = Loop.NONE
    # What happens when it finishes or is stopped.
    ending: Ending = Ending.HOLD
    # Delay between one lamp and the next. 0 changes all lamps together.
    wave_seconds: int = Field(default=0, ge=0, le=60 * 60)
    # Each lamp begins with its own colour, spread over the gradient, instead of the wave.
    random_start: bool = False

    @model_validator(mode="after")
    def _takes_time(self) -> Self:
        if self.duration <= 0:
            raise ValueError("The steps after the first need a duration")
        return self

    @property
    def duration(self) -> int:
        """Length of one pass in seconds."""
        return sum(stop.seconds for stop in self.stops[1:])

    @property
    def period(self) -> int:
        """Time before the colours repeat."""
        return 2 * self.duration if self.loop is Loop.PINGPONG else self.duration


def temp_to_rgb(kelvin: int) -> tuple[int, int, int]:
    """Approximate colour of white light (Tanner Helland's fit), for mixing with colours."""
    hundreds = kelvin / 100
    red = 255.0 if hundreds <= 66 else 329.698727446 * (hundreds - 60) ** -0.1332047592
    if hundreds <= 66:
        green = 99.4708025861 * math.log(hundreds) - 161.1195681661
        blue = 138.5177312231 * math.log(hundreds - 10) - 305.0447927307
    else:
        green = 288.1221695283 * (hundreds - 60) ** -0.0755148492
        blue = 255.0
    return tuple(round(max(0.0, min(255.0, value))) for value in (red, green, blue))  # type: ignore[return-value]


def _lerp(start: float, end: float, part: float) -> int:
    return round(start + (end - start) * part)


def _mix(start: Stop, end: Stop, part: float) -> Light:
    brightness = _lerp(start.brightness, end.brightness, part)
    if part <= 0 or part >= 1:
        stop = start if part <= 0 else end
        return Light(on=True, brightness=brightness, color=stop.color, temp=stop.temp)
    if start.temp and end.temp:
        return Light(on=True, brightness=brightness, temp=_lerp(start.temp, end.temp, part))
    first = to_rgb(start.color) if start.color else temp_to_rgb(start.temp or 0)
    second = to_rgb(end.color) if end.color else temp_to_rgb(end.temp or 0)
    mixed = [_lerp(a, b, part) for a, b in zip(first, second, strict=True)]
    # Blue to red would dim to half-strength purple halfway; brightness is set separately.
    scale = _lerp(max(first), max(second), part) / max(mixed)
    red, green, blue = (min(255, round(value * scale)) for value in mixed)
    return Light(on=True, brightness=brightness, color=to_hex(red, green, blue))


def frame(spec: GradientSpec, elapsed: float) -> Light:
    """The light `elapsed` seconds after a lamp started. Negative means not started yet."""
    total = spec.duration
    position = max(0.0, elapsed)
    if spec.loop is Loop.RESTART:
        position %= total
    elif spec.loop is Loop.PINGPONG:
        position %= 2 * total
        position = min(position, 2 * total - position)
    for start, end in zip(spec.stops, spec.stops[1:], strict=False):
        if position < end.seconds:
            return _mix(start, end, position / end.seconds)
        position -= end.seconds
    return _mix(spec.stops[-2], spec.stops[-1], 1)


def spread(spec: GradientSpec, count: int) -> list[float]:
    """Moments for `count` lamps to start at, each with another colour, spread evenly.

    Colours are only counted once, so lamps do not share one during a pause or a return.
    """
    samples = 1000
    seen: dict[tuple[str | None, int | None], float] = {}
    # Pingpong covers every colour on the way there, including the far end.
    for index in range(samples + (spec.loop is Loop.PINGPONG)):
        moment = index * spec.duration / samples
        light = frame(spec, moment)
        seen.setdefault((light.color, light.temp), moment)
    moments = list(seen.values())
    starts = [moments[int((lamp + 0.5) * len(moments) / count)] for lamp in range(count)]
    if spec.loop is Loop.PINGPONG:
        # Every other lamp is on the way back, so they do not move as one bunch.
        return [spec.period - start if lamp % 2 else start for lamp, start in enumerate(starts)]
    return starts
