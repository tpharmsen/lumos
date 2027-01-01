from typing import Annotated, Literal

from fastapi import APIRouter, Path
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from lumos.api.deps import ServicesDep
from lumos.lamps import Target
from lumos.light import SCENES, Light

router = APIRouter(tags=["lamps"])

Mac = Annotated[str, Path(pattern=r"^[0-9a-f]{12}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class RoomOut(BaseModel):
    id: int
    name: str


class LampOut(BaseModel):
    mac: str
    name: str
    room_id: int | None
    ip: str
    model: str
    # Null when the lamp does not answer.
    light: Light | None


class HomeOut(BaseModel):
    rooms: list[RoomOut]
    lamps: list[LampOut]


class ControlRequest(BaseModel):
    target: Target
    light: Light


class ControlOut(BaseModel):
    failed: list[str]


class LampUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    room_id: int | None = None


class RoomRequest(BaseModel):
    name: Name


class MoveRequest(BaseModel):
    step: Literal[-1, 1]


class ScanOut(BaseModel):
    found: int
    # The address range that was searched.
    subnet: str


class SceneOut(BaseModel):
    id: int
    name: str
    has_speed: bool = Field(description="Moving effects can be sped up or slowed down.")


@router.get("/lamps")
async def home(services: ServicesDep) -> HomeOut:
    states = await services.lamps.states()
    return HomeOut(
        rooms=[RoomOut(id=r.id, name=r.name) for r in await services.lamps.rooms()],
        lamps=[
            LampOut(
                mac=s.lamp.mac,
                name=s.lamp.name,
                room_id=s.lamp.room_id,
                ip=s.lamp.ip,
                model=s.lamp.model,
                light=s.light,
            )
            for s in states
        ],
    )


@router.post("/lamps/control")
async def control(body: ControlRequest, services: ServicesDep) -> ControlOut:
    macs = await services.lamps.resolve(body.target)
    return ControlOut(failed=await services.runner.apply(dict.fromkeys(macs, body.light)))


@router.post("/lamps/scan")
async def scan(services: ServicesDep) -> ScanOut:
    found = await services.lamps.scan()
    return ScanOut(found=found, subnet=str(services.settings.lan_subnet))


@router.patch("/lamps/{mac}", status_code=204)
async def update_lamp(mac: Mac, body: LampUpdate, services: ServicesDep) -> None:
    # Only what was sent: a null room takes the lamp out of its room.
    changes = body.model_dump(exclude_unset=True)
    if changes.get("name") is None:
        changes.pop("name", None)
    await services.lamps.update_lamp(mac, changes)


@router.delete("/lamps/{mac}", status_code=204)
async def forget_lamp(mac: Mac, services: ServicesDep) -> None:
    await services.runner.release([mac])
    await services.lamps.forget(mac)


@router.post("/lamps/{mac}/move", status_code=204)
async def move_lamp(mac: Mac, body: MoveRequest, services: ServicesDep) -> None:
    await services.lamps.move_lamp(mac, body.step)


@router.post("/lamps/{mac}/identify", status_code=204)
async def identify(mac: Mac, services: ServicesDep) -> None:
    """Blink a lamp and put it back, to see which one it is."""
    await services.lamps.identify(mac, services.runner.locks[mac])


@router.post("/rooms", status_code=204)
async def create_room(body: RoomRequest, services: ServicesDep) -> None:
    await services.lamps.create_room(body.name)


@router.patch("/rooms/{room_id}", status_code=204)
async def rename_room(room_id: int, body: RoomRequest, services: ServicesDep) -> None:
    await services.lamps.rename_room(room_id, body.name)


@router.delete("/rooms/{room_id}", status_code=204)
async def delete_room(room_id: int, services: ServicesDep) -> None:
    await services.lamps.delete_room(room_id)


@router.post("/rooms/{room_id}/move", status_code=204)
async def move_room(room_id: int, body: MoveRequest, services: ServicesDep) -> None:
    await services.lamps.move_room(room_id, body.step)


@router.get("/scenes")
async def scenes() -> list[SceneOut]:
    return [SceneOut(id=key, name=name, has_speed=speed) for key, (name, speed) in SCENES.items()]
