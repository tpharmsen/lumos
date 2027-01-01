"""The lamps on the network: finding them, naming them and talking to them."""

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import func, select

from lumos.config import Settings
from lumos.db import Database, Lamp, Room
from lumos.errors import ConflictError, LampError, NotFoundError
from lumos.light import Light
from lumos.wiz import Params, WizClient

logger = logging.getLogger(__name__)
STATE_CACHE_SECONDS = 1.5


class Target(BaseModel):
    """All lamps, one room or one lamp."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["all", "room", "lamp"]
    # Room number or lamp MAC address; unused for "all".
    id: str | None = None

    @model_validator(mode="after")
    def _has_id(self) -> Target:
        if (self.type == "all") != (self.id is None):
            raise ValueError("A room or lamp target needs an id, and 'all' takes none")
        return self


@dataclass(frozen=True)
class LampState:
    lamp: Lamp
    # None when the lamp does not answer, for example because its switch is off.
    light: Light | None


class LampService:
    def __init__(self, settings: Settings, database: Database, wiz: WizClient) -> None:
        self._settings = settings
        self._database = database
        self.wiz = wiz
        self._scan_lock = asyncio.Lock()
        self._state_lock = asyncio.Lock()
        self._states: dict[str, Light | None] = {}
        self._states_at = 0.0
        # Set when a lamp may have moved to another address.
        self.rescan = asyncio.Event()

    async def lamps(self) -> list[Lamp]:
        """In display order, which is also the order a wave travels in."""
        async with self._database.session() as session:
            rows = await session.execute(
                select(Lamp)
                .outerjoin(Room)
                .order_by(Room.position.is_(None), Room.position, Lamp.position, Lamp.mac)
            )
            return list(rows.scalars())

    async def rooms(self) -> list[Room]:
        async with self._database.session() as session:
            rows = await session.execute(select(Room).order_by(Room.position, Room.id))
            return list(rows.scalars())

    async def lamp(self, mac: str) -> Lamp:
        async with self._database.session() as session:
            lamp = await session.get(Lamp, mac)
        if not lamp:
            raise NotFoundError("Unknown lamp")
        return lamp

    async def resolve(self, target: Target) -> list[str]:
        lamps = await self.lamps()
        if target.type == "room":
            lamps = [lamp for lamp in lamps if str(lamp.room_id) == target.id]
        elif target.type == "lamp":
            lamps = [lamp for lamp in lamps if lamp.mac == target.id]
        if not lamps:
            raise NotFoundError("There are no lamps there")
        return [lamp.mac for lamp in lamps]

    async def read(self, mac: str) -> Params:
        lamp = await self.lamp(mac)
        try:
            pilot = await self.wiz.get_pilot(lamp.ip)
        except LampError:
            raise LampError(f"{lamp.name} did not answer") from None
        if pilot.get("mac") != mac:
            self.rescan.set()
            raise LampError(f"{lamp.name} has moved to another address; searching again")
        return pilot

    async def send(self, mac: str, light: Light) -> None:
        lamp = await self.lamp(mac)
        if params := light.params():
            try:
                await self.wiz.set_pilot(lamp.ip, params)
            finally:
                self._states_at = 0.0

    async def identify(self, mac: str, lock: asyncio.Lock) -> None:
        async with lock:
            before = Light.from_pilot(await self.read(mac))
            for on in (False, True) if before.on else (True, False):
                await self.send(mac, Light(on=on, brightness=100 if on else None))
                await asyncio.sleep(0.8)
            await self.send(mac, before)

    async def states(self) -> list[LampState]:
        """Current state of every lamp. Shared between viewers for a moment."""
        lamps = await self.lamps()
        async with self._state_lock:
            stale = time.monotonic() - self._states_at > STATE_CACHE_SECONDS
            if stale or any(lamp.mac not in self._states for lamp in lamps):
                lights = await asyncio.gather(*(self._light(lamp.mac) for lamp in lamps))
                self._states = {lamp.mac: light for lamp, light in zip(lamps, lights, strict=True)}
                self._states_at = time.monotonic()
            return [LampState(lamp, self._states[lamp.mac]) for lamp in lamps]

    async def _light(self, mac: str) -> Light | None:
        try:
            return Light.from_pilot(await self.read(mac))
        except LampError, NotFoundError:
            return None

    async def scan(self) -> int:
        """Search the home network and record new lamps and changed addresses."""
        async with self._scan_lock:
            self.rescan.clear()
            hosts = [str(host) for host in self._settings.lan_subnet.hosts()]
            found = await self.wiz.scan(hosts)
            # Sockets and plugs answer too.
            bulbs = {
                host: config
                for host, config in found.items()
                if config.get("mac") and "SOCKET" not in str(config.get("moduleName"))
            }
            async with self._database.session() as session:
                for host, config in sorted(bulbs.items(), key=lambda item: item[1]["mac"]):
                    mac, model = config["mac"], str(config.get("moduleName", ""))
                    if lamp := await session.get(Lamp, mac):
                        lamp.ip, lamp.model = host, model
                        continue
                    room = await self._room_for(session, config.get("roomId"))
                    count = await session.scalar(select(func.count()).select_from(Lamp)) or 0
                    session.add(
                        Lamp(
                            mac=mac,
                            name=f"Lamp {count + 1}",
                            room_id=room,
                            position=count,
                            ip=host,
                            model=model,
                        )
                    )
                    logger.info("Found a new lamp at %s", host)
            self._states_at = 0.0
            logger.info("Searched %s: %d lamps answered", self._settings.lan_subnet, len(bulbs))
            return len(bulbs)

    async def _room_for(self, session, wiz_room_id: object) -> int | None:  # type: ignore[no-untyped-def]
        if not isinstance(wiz_room_id, int) or not wiz_room_id:
            return None
        room = await session.scalar(select(Room).where(Room.wiz_room_id == wiz_room_id))
        if not room:
            count = await session.scalar(select(func.count()).select_from(Room)) or 0
            room = Room(name=f"Room {count + 1}", position=count, wiz_room_id=wiz_room_id)
            session.add(room)
            await session.flush()
        return int(room.id)

    async def update_lamp(self, mac: str, changes: dict[str, object]) -> None:
        async with self._database.session() as session:
            lamp = await session.get(Lamp, mac)
            if not lamp:
                raise NotFoundError("Unknown lamp")
            if room_id := changes.get("room_id"):
                if not await session.get(Room, room_id):
                    raise NotFoundError("Unknown room")
            for name, value in changes.items():
                setattr(lamp, name, value)

    async def forget(self, mac: str) -> None:
        async with self._database.session() as session:
            lamp = await session.get(Lamp, mac)
            if not lamp:
                raise NotFoundError("Unknown lamp")
            await session.delete(lamp)
        self._states_at = 0.0

    async def move_lamp(self, mac: str, step: int) -> None:
        """Swap a lamp with its neighbour in the same room."""
        lamps = await self.lamps()
        me = await self.lamp(mac)
        group = [lamp.mac for lamp in lamps if lamp.room_id == me.room_id]
        _swap(group, mac, step)
        async with self._database.session() as session:
            for position, other in enumerate(group):
                if lamp := await session.get(Lamp, other):
                    lamp.position = position

    async def create_room(self, name: str) -> None:
        async with self._database.session() as session:
            last = await session.scalar(select(func.max(Room.position)))
            session.add(Room(name=name, position=0 if last is None else last + 1))

    async def rename_room(self, room_id: int, name: str) -> None:
        async with self._database.session() as session:
            room = await session.get(Room, room_id)
            if not room:
                raise NotFoundError("Unknown room")
            room.name = name

    async def delete_room(self, room_id: int) -> None:
        async with self._database.session() as session:
            room = await session.get(Room, room_id)
            if not room:
                raise NotFoundError("Unknown room")
            if await session.scalar(select(Lamp).where(Lamp.room_id == room_id).limit(1)):
                raise ConflictError("Move the lamps out of this room first")
            await session.delete(room)

    async def move_room(self, room_id: int, step: int) -> None:
        ids = [room.id for room in await self.rooms()]
        if room_id not in ids:
            raise NotFoundError("Unknown room")
        _swap(ids, room_id, step)
        async with self._database.session() as session:
            for position, other in enumerate(ids):
                if room := await session.get(Room, other):
                    room.position = position


def _swap[T](items: list[T], item: T, step: int) -> None:
    index = items.index(item)
    other = index + step
    if 0 <= other < len(items):
        items[index], items[other] = items[other], items[index]
