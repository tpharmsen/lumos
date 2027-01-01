from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from lumos.api.deps import ServicesDep
from lumos.scheduler import ScheduleSpec

router = APIRouter(prefix="/schedules", tags=["schedules"])


class ScheduleOut(BaseModel):
    id: int
    spec: ScheduleSpec
    next_run: datetime | None


class SchedulesOut(BaseModel):
    items: list[ScheduleOut]
    # False until the location is configured.
    sun_available: bool


@router.get("")
async def schedules(services: ServicesDep) -> SchedulesOut:
    return SchedulesOut(
        items=[
            ScheduleOut(id=key, spec=spec, next_run=upcoming)
            for key, spec, upcoming in await services.schedules.all()
        ],
        sun_available=services.schedules.sun_available,
    )


@router.post("", status_code=204)
async def create_schedule(body: ScheduleSpec, services: ServicesDep) -> None:
    await services.schedules.save(body)


@router.put("/{schedule_id}", status_code=204)
async def update_schedule(schedule_id: int, body: ScheduleSpec, services: ServicesDep) -> None:
    await services.schedules.save(body, schedule_id)


@router.delete("/{schedule_id}", status_code=204)
async def delete_schedule(schedule_id: int, services: ServicesDep) -> None:
    await services.schedules.delete(schedule_id)
