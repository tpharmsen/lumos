"""What a lamp is doing, or should do, and its translation to WiZ parameters."""

from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from lumos.wiz import Params

MIN_TEMP, MAX_TEMP = 2200, 6500
MIN_BRIGHTNESS = 10

HexColor = Annotated[str, Field(pattern=r"^#[0-9a-f]{6}$")]
Brightness = Annotated[int, Field(ge=MIN_BRIGHTNESS, le=100)]
Temperature = Annotated[int, Field(ge=MIN_TEMP, le=MAX_TEMP)]

# Scene ids of the WiZ firmware. The second value marks moving effects, which have a speed.
SCENES: dict[int, tuple[str, bool]] = {
    1: ("Ocean", True), 2: ("Romance", True), 3: ("Sunset", True), 4: ("Party", True),
    5: ("Fireplace", True), 6: ("Cozy", False), 7: ("Forest", True), 8: ("Pastel colours", True),
    9: ("Wake up", True), 10: ("Bedtime", True), 11: ("Warm white", False),
    12: ("Daylight", False), 13: ("Cool white", False), 14: ("Night light", False),
    15: ("Focus", False), 16: ("Relax", False), 17: ("True colours", False),
    18: ("TV time", False), 19: ("Plant growth", False), 20: ("Spring", True),
    21: ("Summer", True), 22: ("Fall", True), 23: ("Deep dive", True), 24: ("Jungle", True),
    25: ("Mojito", True), 26: ("Club", True), 27: ("Christmas", True), 28: ("Halloween", True),
    29: ("Candlelight", True), 30: ("Golden white", True), 31: ("Pulse", True),
    32: ("Steampunk", True),
}  # fmt: skip


def to_rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def to_hex(red: int, green: int, blue: int) -> str:
    return f"#{red:02x}{green:02x}{blue:02x}"


# Colours here are screen (sRGB) colours. A screen's half value gives about a fifth of the
# light, but a lamp's LEDs are linear, so sending them unchanged turns orange into yellow.
GAMMA = 2.2


def lamp_channels(color: str) -> tuple[int, int, int]:
    """The LED levels that look like this screen colour."""
    screen = to_rgb(color)
    levels = [round(255 * (value / 255) ** GAMMA) for value in screen]
    # A very dark colour must not round to black, which a lamp refuses.
    if any(screen) and not any(levels):
        levels = [int(value == max(screen)) for value in screen]
    return levels[0], levels[1], levels[2]


def screen_color(red: int, green: int, blue: int) -> str:
    """The screen colour that looks like these LED levels."""
    levels = (red, green, blue)
    return to_hex(*(round(255 * (value / 255) ** (1 / GAMMA)) for value in levels))


class Light(BaseModel):
    """Fields left out are not changed. At most one of color, temp and scene is used."""

    model_config = ConfigDict(extra="forbid")

    on: bool | None = None
    brightness: Brightness | None = None
    color: HexColor | None = None
    # The separate white LEDs, which the WiZ app can mix into a colour.
    cold: int | None = Field(default=None, ge=0, le=255)
    warm: int | None = Field(default=None, ge=0, le=255)
    temp: Temperature | None = None
    scene: int | None = None
    speed: int | None = Field(default=None, ge=10, le=200)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if sum(value is not None for value in (self.color, self.temp, self.scene)) > 1:
            raise ValueError("Choose a colour, a white temperature or a scene, not several")
        if self.scene is not None and self.scene not in SCENES:
            raise ValueError("Unknown scene")
        if self.color == "#000000" and not (self.cold or self.warm):
            raise ValueError("A lamp cannot show black; turn it off instead")
        return self

    def params(self) -> Params:
        params: Params = {}
        if self.brightness is not None:
            params["dimming"] = self.brightness
        if self.color is not None:
            red, green, blue = lamp_channels(self.color)
            params |= {"r": red, "g": green, "b": blue, "c": self.cold or 0, "w": self.warm or 0}
        elif self.temp is not None:
            params["temp"] = self.temp
        elif self.scene is not None:
            params["sceneId"] = self.scene
        if self.speed is not None:
            params["speed"] = self.speed
        # A lamp that stays off still remembers the rest for when it is switched on.
        if self.on is False:
            params["state"] = False
        elif params or self.on:
            params["state"] = True
        return params

    @classmethod
    def from_pilot(cls, pilot: Params) -> Self:
        def clamp(value: object, low: int, high: int) -> int | None:
            return max(low, min(high, value)) if isinstance(value, int) else None

        values: Params = {
            "on": bool(pilot.get("state")),
            "brightness": clamp(pilot.get("dimming"), MIN_BRIGHTNESS, 100),
        }
        channels = [clamp(pilot.get(key), 0, 255) or 0 for key in ("r", "g", "b", "c", "w")]
        if pilot.get("sceneId") in SCENES:
            values |= {"scene": pilot["sceneId"], "speed": clamp(pilot.get("speed"), 10, 200)}
        elif pilot.get("temp"):
            values["temp"] = clamp(pilot["temp"], MIN_TEMP, MAX_TEMP)
        elif any(channels):
            red, green, blue, cold, warm = channels
            values |= {"color": screen_color(red, green, blue), "cold": cold, "warm": warm}
        return cls(**values)
