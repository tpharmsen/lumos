"""Builds everything the API needs from the settings."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from lumos.auth import LoginLimiter, PasswordVerifier, SessionSigner
from lumos.config import Settings
from lumos.db import Database
from lumos.lamps import LampService
from lumos.runner import GradientRunner
from lumos.scheduler import ScheduleService
from lumos.wiz import WizClient


@dataclass(frozen=True)
class Services:
    settings: Settings
    passwords: PasswordVerifier
    sessions: SessionSigner
    limiter: LoginLimiter
    database: Database
    lamps: LampService
    runner: GradientRunner
    schedules: ScheduleService


@asynccontextmanager
async def open_services(settings: Settings) -> AsyncIterator[Services]:
    passwords = PasswordVerifier(settings.password_hash.get_secret_value())
    database = Database(f"sqlite+aiosqlite:///{settings.database_path}")
    wiz = WizClient(settings.wiz_port)
    await wiz.open()
    try:
        lamps = LampService(settings, database, wiz)
        runner = GradientRunner(database, lamps)
        await runner.load()
        yield Services(
            settings=settings,
            passwords=passwords,
            sessions=SessionSigner(
                settings.session_secret.get_secret_value(), settings.session_ttl_seconds
            ),
            limiter=LoginLimiter(),
            database=database,
            lamps=lamps,
            runner=runner,
            schedules=ScheduleService(settings, database, lamps, runner),
        )
    finally:
        wiz.close()
        await database.close()
