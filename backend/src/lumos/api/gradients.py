from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from lumos.api.deps import ServicesDep
from lumos.db import Gradient, Schedule, utcnow
from lumos.errors import ConflictError, NotFoundError
from lumos.gradient import GradientSpec
from lumos.lamps import Target

router = APIRouter(prefix="/gradients", tags=["gradients"])


class GradientOut(BaseModel):
    id: int
    spec: GradientSpec


class StartRequest(BaseModel):
    target: Target


class RunOut(BaseModel):
    id: int
    gradient_id: int
    name: str
    lamps: list[str]
    elapsed_seconds: float
    # One pass of the gradient, including the wave.
    length_seconds: float
    looping: bool


@router.get("")
async def gradients(services: ServicesDep) -> list[GradientOut]:
    async with services.database.session() as session:
        rows = (await session.execute(select(Gradient).order_by(Gradient.id))).scalars()
        return [GradientOut.model_validate(row, from_attributes=True) for row in rows]


@router.post("", status_code=204)
async def create_gradient(body: GradientSpec, services: ServicesDep) -> None:
    async with services.database.session() as session:
        session.add(Gradient(spec=body.model_dump(mode="json")))


@router.get("/runs")
async def runs(services: ServicesDep) -> list[RunOut]:
    now = utcnow()
    return [
        RunOut(
            id=run.id,
            gradient_id=run.gradient_id,
            name=run.spec.name,
            lamps=list(run.members),
            elapsed_seconds=(now - run.started_at).total_seconds(),
            length_seconds=run.length,
            looping=run.spec.loop != "none",
        )
        for run in services.runner.runs()
    ]


@router.delete("/runs/{run_id}", status_code=204)
async def stop_run(run_id: int, services: ServicesDep) -> None:
    await services.runner.stop(run_id)


@router.put("/{gradient_id}", status_code=204)
async def update_gradient(gradient_id: int, body: GradientSpec, services: ServicesDep) -> None:
    async with services.database.session() as session:
        row = await session.get(Gradient, gradient_id)
        if not row:
            raise NotFoundError("Unknown gradient")
        row.spec = body.model_dump(mode="json")


@router.delete("/{gradient_id}", status_code=204)
async def delete_gradient(gradient_id: int, services: ServicesDep) -> None:
    async with services.database.session() as session:
        row = await session.get(Gradient, gradient_id)
        if not row:
            raise NotFoundError("Unknown gradient")
        for schedule in (await session.execute(select(Schedule))).scalars():
            action = schedule.data["action"]
            if action["type"] == "gradient" and action["gradient_id"] == gradient_id:
                raise ConflictError(f"The schedule {schedule.data['name']!r} uses this gradient")
        await session.delete(row)


@router.post("/{gradient_id}/start", status_code=204)
async def start_gradient(gradient_id: int, body: StartRequest, services: ServicesDep) -> None:
    async with services.database.session() as session:
        row = await session.get(Gradient, gradient_id)
    if not row:
        raise NotFoundError("Unknown gradient")
    macs = await services.lamps.resolve(body.target)
    await services.runner.start(gradient_id, GradientSpec.model_validate(row.spec), macs)
