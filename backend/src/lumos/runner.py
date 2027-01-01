"""Runs gradients, and makes sure anything done by hand takes over from them."""

import asyncio
import logging
import random
from collections import defaultdict, deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import delete, select

from lumos.db import Database, Run, utcnow
from lumos.errors import LampError, NotFoundError
from lumos.gradient import Ending, GradientSpec, Loop, frame
from lumos.lamps import LampService
from lumos.light import Light, lamp_channels
from lumos.wiz import Params

logger = logging.getLogger(__name__)
CHECK_SECONDS = 3.0
# Commands travel over UDP, so the current colour is repeated now and then.
REPEAT_SECONDS = 15.0


@dataclass
class Member:
    mac: str
    offset: float
    # How the lamp was before, if it answered.
    previous: Light | None
    history: deque[Light] = field(default_factory=lambda: deque(maxlen=4))
    sent_at: datetime | None = None
    checked_at: datetime | None = None
    strikes: int = 0


@dataclass
class ActiveRun:
    id: int
    gradient_id: int
    spec: GradientSpec
    started_at: datetime
    members: dict[str, Member]

    @property
    def length(self) -> float:
        """Until the last lamp finishes one pass."""
        return self.spec.duration + max((m.offset for m in self.members.values()), default=0)

    def stored_members(self) -> list[dict[str, object]]:
        return [
            {
                "mac": m.mac,
                "offset": m.offset,
                "previous": m.previous.model_dump(exclude_none=True) if m.previous else None,
            }
            for m in self.members.values()
        ]


def matches(pilot: Params, sent: Light) -> bool:
    """Whether the lamp still shows what was sent to it."""
    if not pilot.get("state") or pilot.get("sceneId"):
        return False
    if abs(pilot.get("dimming", 0) - (sent.brightness or 0)) > 1:
        return False
    if sent.temp is not None:
        return bool(abs(pilot.get("temp", 0) - sent.temp) <= 100)
    if pilot.get("temp") or sent.color is None:
        return False
    shown = (pilot.get("r", 0), pilot.get("g", 0), pilot.get("b", 0))
    return all(abs(a - b) <= 3 for a, b in zip(shown, lamp_channels(sent.color), strict=True))


class GradientRunner:
    def __init__(self, database: Database, lamps: LampService) -> None:
        self._database = database
        self._lamps = lamps
        self._runs: dict[int, ActiveRun] = {}
        # Several lamps of one run can finish at the same moment.
        self._save_lock = asyncio.Lock()
        # Held while commanding a lamp, so a tick cannot overwrite a manual change.
        self.locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    def runs(self) -> list[ActiveRun]:
        return list(self._runs.values())

    async def load(self) -> None:
        async with self._database.session() as session:
            rows = list((await session.execute(select(Run))).scalars())
        for row in rows:
            members = {
                item["mac"]: Member(
                    item["mac"],
                    item["offset"],
                    Light.model_validate(item["previous"]) if item["previous"] else None,
                )
                for item in row.members
            }
            spec = GradientSpec.model_validate(row.spec)
            self._runs[row.id] = ActiveRun(row.id, row.gradient_id, spec, row.started_at, members)

    async def start(self, gradient_id: int, spec: GradientSpec, macs: list[str]) -> None:
        async def current(mac: str) -> Light | None:
            # A lamp already in a gradient goes back to how it was before that one.
            for run in self._runs.values():
                if mac in run.members:
                    return run.members[mac].previous
            try:
                return Light.from_pilot(await self._lamps.read(mac))
            except LampError:
                return None

        async def answers(mac: str) -> bool:
            try:
                await self._lamps.read(mac)
            except LampError:
                return False
            return True

        if not any(await asyncio.gather(*(answers(mac) for mac in macs))):
            raise LampError("None of these lamps answer")
        previous = await asyncio.gather(*(current(mac) for mac in macs))
        await self.release(macs)

        def offset(index: int) -> float:
            # A negative offset puts the lamp that far into the gradient already.
            if spec.random_start:
                return -random.uniform(0, spec.period)  # noqa: S311 - only picks a colour
            return index * spec.wave_seconds

        members = {
            mac: Member(mac, offset(index), before)
            for index, (mac, before) in enumerate(zip(macs, previous, strict=True))
        }
        run = ActiveRun(0, gradient_id, spec, utcnow(), members)
        async with self._database.session() as session:
            row = Run(
                gradient_id=gradient_id,
                spec=spec.model_dump(mode="json"),
                members=run.stored_members(),
                started_at=run.started_at,
            )
            session.add(row)
            await session.flush()
            run.id = row.id
        self._runs[run.id] = run
        await self.tick()

    async def release(self, macs: Iterable[str]) -> None:
        """Take lamps out of any gradient, leaving their light as it is."""
        wanted = set(macs)
        for run in list(self._runs.values()):
            if gone := wanted & run.members.keys():
                for mac in gone:
                    del run.members[mac]
                await self._save(run)

    async def apply(self, lights: Mapping[str, Light]) -> list[str]:
        """A change made by a person or a schedule. Returns the lamps that failed."""
        await self.release(lights)

        async def send(mac: str, light: Light) -> str | None:
            async with self.locks[mac]:
                try:
                    await self._lamps.send(mac, light)
                except LampError:
                    return (await self._lamps.lamp(mac)).name
            return None

        results = await asyncio.gather(*(send(mac, light) for mac, light in lights.items()))
        failed = [name for name in results if name]
        if failed and len(failed) == len(lights):
            raise LampError(f"No answer from {', '.join(failed)}")
        return failed

    async def stop(self, run_id: int) -> None:
        run = self._runs.get(run_id)
        if not run:
            raise NotFoundError("That gradient is no longer running")
        members = list(run.members.values())
        run.members.clear()
        await self._save(run)

        async def end(member: Member) -> None:
            async with self.locks[member.mac]:
                try:
                    await self._end(run.spec, member)
                except LampError as exc:
                    logger.warning("Could not finish gradient: %s", exc)

        await asyncio.gather(*(end(member) for member in members))

    async def tick(self) -> None:
        await asyncio.gather(
            *(
                self._step(run, member)
                for run in list(self._runs.values())
                for member in list(run.members.values())
            )
        )

    async def _step(self, run: ActiveRun, member: Member) -> None:
        async with self.locks[member.mac]:
            if run.members.get(member.mac) is not member:
                return
            now = utcnow()
            elapsed = (now - run.started_at).total_seconds() - member.offset
            target = frame(run.spec, elapsed)
            done = run.spec.loop is Loop.NONE and elapsed >= run.spec.duration
            changed = not member.history or member.history[-1] != target
            repeat = not member.sent_at or (now - member.sent_at).total_seconds() >= REPEAT_SECONDS
            check = (
                not member.checked_at or (now - member.checked_at).total_seconds() >= CHECK_SECONDS
            )
            if not (changed or repeat or check or done):
                return
            try:
                pilot = await self._lamps.read(member.mac)
                if member.history and not any(matches(pilot, sent) for sent in member.history):
                    member.strikes += 1
                    # Confirmed on a second look before giving the lamp up.
                    if member.strikes >= 2:
                        logger.info("Lamp %s was changed by hand; leaving it", member.mac)
                        await self._drop(run, member)
                    return
                member.strikes, member.checked_at = 0, now
                if changed or repeat or done:
                    member.history.append(target)
                    member.sent_at = now
                    await self._lamps.send(member.mac, target)
                if done:
                    await self._end(run.spec, member)
                    await self._drop(run, member)
            except LampError as exc:
                logger.debug("Gradient step skipped: %s", exc)
                # Do not wait forever for a lamp that was switched off.
                if done and elapsed > run.spec.duration + 60:
                    await self._drop(run, member)
            except NotFoundError:
                await self._drop(run, member)

    async def _end(self, spec: GradientSpec, member: Member) -> None:
        if spec.ending is Ending.OFF:
            await self._lamps.send(member.mac, Light(on=False))
        elif spec.ending is Ending.RESTORE and member.previous:
            await self._lamps.send(member.mac, member.previous)

    async def _drop(self, run: ActiveRun, member: Member) -> None:
        if run.members.get(member.mac) is member:
            del run.members[member.mac]
            await self._save(run)

    async def _save(self, run: ActiveRun) -> None:
        async with self._save_lock:
            if not run.members:
                self._runs.pop(run.id, None)
            async with self._database.session() as session:
                if not run.members:
                    await session.execute(delete(Run).where(Run.id == run.id))
                elif row := await session.get(Run, run.id):
                    row.members = run.stored_members()
