from datetime import UTC, date, datetime, timedelta

from fakes import FakeLamp

from lumos.config import Settings
from lumos.db import Schedule
from lumos.scheduler import ScheduleSpec, due_day, fire_time, next_run
from lumos.services import Services
from lumos.sun import sun_time


def spec(**values: object) -> ScheduleSpec:
    base = {
        "name": "s",
        "days": list(range(7)),
        "trigger": "time",
        "time": "07:00",
        "action": {"type": "off"},
        "target": {"type": "all"},
    }
    return ScheduleSpec.model_validate(base | values)


def close(actual: datetime | None, hour: int, minute: int) -> bool:
    assert actual
    expected = actual.replace(hour=hour, minute=minute)
    return abs(actual - expected) < timedelta(minutes=3)


def test_sun_matches_published_times_for_amsterdam() -> None:
    assert close(sun_time(date(2026, 6, 21), 52.37, 4.90, rising=True), 3, 18)
    assert close(sun_time(date(2026, 6, 21), 52.37, 4.90, rising=False), 20, 6)
    assert close(sun_time(date(2026, 12, 21), 52.37, 4.90, rising=True), 7, 48)
    assert close(sun_time(date(2026, 12, 21), 52.37, 4.90, rising=False), 15, 29)
    assert sun_time(date(2026, 6, 21), 80, 0, rising=True) is None


def test_clock_time_follows_summer_time(settings: Settings) -> None:
    assert fire_time(spec(), date(2026, 1, 5), settings) == datetime(2026, 1, 5, 6, tzinfo=UTC)
    assert fire_time(spec(), date(2026, 7, 6), settings) == datetime(2026, 7, 6, 5, tzinfo=UTC)
    # 2026-01-05 is a Monday.
    assert fire_time(spec(days=[1]), date(2026, 1, 5), settings) is None
    assert next_run(spec(days=[1]), datetime(2026, 1, 5, 12, tzinfo=UTC), settings) == datetime(
        2026, 1, 6, 6, tzinfo=UTC
    )
    assert next_run(spec(enabled=False), datetime(2026, 1, 5, tzinfo=UTC), settings) is None


def test_due_once_and_not_long_after(settings: Settings) -> None:
    at = datetime(2026, 1, 5, 6, tzinfo=UTC)
    row = Schedule(updated_at=at - timedelta(days=1), last_fired=None)
    assert due_day(spec(), row, at - timedelta(seconds=1), settings) is None
    assert due_day(spec(), row, at + timedelta(seconds=30), settings) == "2026-01-05"
    assert due_day(spec(), row, at + timedelta(minutes=3), settings) is None
    row.last_fired = "2026-01-05"
    assert due_day(spec(), row, at + timedelta(seconds=30), settings) is None
    # Saved just after its time: wait for tomorrow.
    row = Schedule(updated_at=at + timedelta(seconds=10), last_fired=None)
    assert due_day(spec(), row, at + timedelta(seconds=30), settings) is None


async def test_tick_runs_the_action(services: Services, fakes: list[FakeLamp]) -> None:
    await services.schedules.save(spec())
    tomorrow = datetime.now(UTC).date() + timedelta(days=1)
    at = fire_time(spec(), tomorrow, services.settings)
    assert at
    await services.schedules.tick(at)
    assert [lamp.pilot["state"] for lamp in fakes] == [False, False]
