"""Weekly schedules at a clock time or relative to sunrise and sunset."""

import logging
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal, Self
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select

from lumos.config import Settings
from lumos.db import Database, Gradient, Preset, Schedule, utcnow
from lumos.errors import InvalidInputError, LumosError, NotFoundError
from lumos.gradient import GradientSpec
from lumos.lamps import LampService, Target
from lumos.light import SCENES, Brightness, Light
from lumos.runner import GradientRunner
from lumos.sun import sun_time

logger = logging.getLogger(__name__)
# A time missed by more than this, because the server was off, is skipped.
GRACE = timedelta(minutes=2)


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["on", "off", "preset", "scene", "gradient"]
    preset_id: int | None = None
    gradient_id: int | None = None
    scene: int | None = None
    brightness: Brightness | None = None

    @model_validator(mode="after")
    def _complete(self) -> Self:
        needed = {"preset": self.preset_id, "gradient": self.gradient_id, "scene": self.scene}
        if self.type in needed and needed[self.type] is None:
            raise ValueError(f"Choose a {self.type}")
        if self.type == "scene" and self.scene not in SCENES:
            raise ValueError("Unknown scene")
        return self


class ScheduleSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    enabled: bool = True
    # 0 is Monday.
    days: list[int] = Field(min_length=1, max_length=7)
    trigger: Literal["time", "sunrise", "sunset"]
    time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    # Added to sunrise or sunset; negative is earlier.
    offset_minutes: int = Field(default=0, ge=-720, le=720)
    action: Action
    # Not used for presets, which remember their lamps.
    target: Target

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if any(day not in range(7) for day in self.days):
            raise ValueError("Days are numbered 0 (Monday) to 6")
        if self.trigger == "time" and not self.time:
            raise ValueError("Choose a time")
        return self


def fire_time(spec: ScheduleSpec, day: date, settings: Settings) -> datetime | None:
    """When the schedule runs for this day, or None if it does not."""
    if day.weekday() not in spec.days:
        return None
    zone = ZoneInfo(settings.timezone)
    if spec.trigger == "time":
        clock = time.fromisoformat(spec.time or "00:00")
        return datetime.combine(day, clock, zone).astimezone(UTC)
    if settings.latitude is None or settings.longitude is None:
        return None
    moment = sun_time(day, settings.latitude, settings.longitude, rising=spec.trigger == "sunrise")
    # Near the poles the sun does not rise or set every day.
    return moment + timedelta(minutes=spec.offset_minutes) if moment else None


def next_run(spec: ScheduleSpec, now: datetime, settings: Settings) -> datetime | None:
    if not spec.enabled:
        return None
    today = now.astimezone(ZoneInfo(settings.timezone)).date()
    times = (fire_time(spec, today + timedelta(days=n), settings) for n in range(-1, 9))
    return min((at for at in times if at and at > now), default=None)


def due_day(spec: ScheduleSpec, row: Schedule, now: datetime, settings: Settings) -> str | None:
    """The day for which the schedule should run now, if any."""
    today = now.astimezone(ZoneInfo(settings.timezone)).date()
    # An offset can push a sunset past midnight, into a neighbouring day.
    for day in (today - timedelta(days=1), today, today + timedelta(days=1)):
        at = fire_time(spec, day, settings)
        if at and max(row.updated_at, now - GRACE) < at <= now and row.last_fired != str(day):
            return str(day)
    return None


class ScheduleService:
    def __init__(
        self, settings: Settings, database: Database, lamps: LampService, runner: GradientRunner
    ) -> None:
        self._settings = settings
        self._database = database
        self._lamps = lamps
        self._runner = runner

    @property
    def sun_available(self) -> bool:
        return self._settings.latitude is not None

    async def all(self) -> list[tuple[int, ScheduleSpec, datetime | None]]:
        async with self._database.session() as session:
            rows = list((await session.execute(select(Schedule).order_by(Schedule.id))).scalars())
        now = utcnow()
        specs = [(row.id, ScheduleSpec.model_validate(row.data)) for row in rows]
        return [(key, spec, next_run(spec, now, self._settings)) for key, spec in specs]

    async def _validate(self, spec: ScheduleSpec) -> None:
        if spec.trigger != "time" and not self.sun_available:
            raise InvalidInputError("Set LUMOS_LATITUDE and LUMOS_LONGITUDE to use the sun")
        async with self._database.session() as session:
            if spec.action.type == "preset" and not await session.get(
                Preset, spec.action.preset_id
            ):
                raise NotFoundError("Unknown preset")
            if spec.action.type == "gradient" and not await session.get(
                Gradient, spec.action.gradient_id
            ):
                raise NotFoundError("Unknown gradient")
        if spec.action.type != "preset":
            await self._lamps.resolve(spec.target)

    async def save(self, spec: ScheduleSpec, schedule_id: int | None = None) -> None:
        await self._validate(spec)
        async with self._database.session() as session:
            if schedule_id is None:
                row = Schedule()
                session.add(row)
            else:
                found = await session.get(Schedule, schedule_id)
                if not found:
                    raise NotFoundError("Unknown schedule")
                row = found
            row.data = spec.model_dump(mode="json")
            row.updated_at = utcnow()
            row.last_fired = None

    async def delete(self, schedule_id: int) -> None:
        async with self._database.session() as session:
            row = await session.get(Schedule, schedule_id)
            if not row:
                raise NotFoundError("Unknown schedule")
            await session.delete(row)

    async def tick(self, now: datetime | None = None) -> None:
        now = now or utcnow()
        due: list[ScheduleSpec] = []
        async with self._database.session() as session:
            for row in (await session.execute(select(Schedule))).scalars():
                spec = ScheduleSpec.model_validate(row.data)
                if spec.enabled and (day := due_day(spec, row, now, self._settings)):
                    row.last_fired = day
                    due.append(spec)
        for spec in due:
            try:
                await self._fire(spec)
            except LumosError as exc:
                logger.warning("Schedule %r failed: %s", spec.name, exc)

    async def _fire(self, spec: ScheduleSpec) -> None:
        action = spec.action
        logger.info("Running schedule %r", spec.name)
        if action.type == "preset":
            async with self._database.session() as session:
                preset = await session.get(Preset, action.preset_id)
            if preset:
                known = {lamp.mac for lamp in await self._lamps.lamps()}
                await self._runner.apply(
                    {
                        mac: Light.model_validate(light)
                        for mac, light in preset.lights.items()
                        if mac in known
                    }
                )
            return
        macs = await self._lamps.resolve(spec.target)
        if action.type == "gradient":
            async with self._database.session() as session:
                gradient = await session.get(Gradient, action.gradient_id)
            if gradient:
                await self._runner.start(
                    gradient.id, GradientSpec.model_validate(gradient.spec), macs
                )
            return
        light = Light(on=action.type != "off")
        if action.type != "off":
            light.brightness = action.brightness
            light.scene = action.scene if action.type == "scene" else None
        await self._runner.apply(dict.fromkeys(macs, light))
