import asyncio

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from lumos.api.deps import ServicesDep
from lumos.api.lamps import ControlOut, Name
from lumos.db import Preset, Schedule
from lumos.errors import ConflictError, LampError, NotFoundError
from lumos.lamps import Target
from lumos.light import Light

router = APIRouter(prefix="/presets", tags=["presets"])


class PresetOut(BaseModel):
    id: int
    name: str
    lights: dict[str, Light]


class PresetRequest(BaseModel):
    name: Name
    target: Target


@router.get("")
async def presets(services: ServicesDep) -> list[PresetOut]:
    async with services.database.session() as session:
        rows = (await session.execute(select(Preset).order_by(Preset.name))).scalars()
        return [PresetOut.model_validate(row, from_attributes=True) for row in rows]


@router.post("", status_code=204)
async def save_preset(body: PresetRequest, services: ServicesDep) -> None:
    """Remember how the chosen lamps are now."""

    async def snapshot(mac: str) -> tuple[str, Light] | None:
        try:
            return mac, Light.from_pilot(await services.lamps.read(mac))
        except LampError:
            return None

    macs = await services.lamps.resolve(body.target)
    found = await asyncio.gather(*(snapshot(mac) for mac in macs))
    lights = dict(item for item in found if item)
    if len(lights) < len(macs):
        # A partial preset would silently leave lamps out later.
        raise LampError("Not every lamp answers, so the preset was not saved")
    async with services.database.session() as session:
        stored = {mac: light.model_dump(exclude_none=True) for mac, light in lights.items()}
        session.add(Preset(name=body.name, lights=stored))


@router.post("/{preset_id}/apply")
async def apply_preset(preset_id: int, services: ServicesDep) -> ControlOut:
    async with services.database.session() as session:
        preset = await session.get(Preset, preset_id)
    if not preset:
        raise NotFoundError("Unknown preset")
    known = {lamp.mac for lamp in await services.lamps.lamps()}
    lights = {
        mac: Light.model_validate(light) for mac, light in preset.lights.items() if mac in known
    }
    return ControlOut(failed=await services.runner.apply(lights))


@router.delete("/{preset_id}", status_code=204)
async def delete_preset(preset_id: int, services: ServicesDep) -> None:
    async with services.database.session() as session:
        preset = await session.get(Preset, preset_id)
        if not preset:
            raise NotFoundError("Unknown preset")
        for schedule in (await session.execute(select(Schedule))).scalars():
            action = schedule.data["action"]
            if action["type"] == "preset" and action["preset_id"] == preset_id:
                raise ConflictError(f"The schedule {schedule.data['name']!r} uses this preset")
        await session.delete(preset)
