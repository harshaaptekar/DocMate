"""Liveness (/healthz) and readiness (/readyz) endpoints.

- /healthz: the process is up. Used by Lambda Web Adapter and smoke tests. No dependencies.
- /readyz: dependencies (Postgres, Valkey) answer. Used before demos and in deploy checks.
"""

import asyncio
from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.api.deps import ResourcesDep

router = APIRouter(tags=["health"])

HEALTH_PATHS = frozenset({"/healthz", "/readyz"})


class Liveness(BaseModel):
    status: Literal["ok"] = "ok"


class CheckOut(BaseModel):
    name: str
    ok: bool
    latency_ms: float
    error: str | None = None


class Readiness(BaseModel):
    status: Literal["ok", "degraded"]
    checks: list[CheckOut]


@router.get("/healthz", response_model=Liveness)
async def healthz() -> Liveness:
    return Liveness()


@router.get("/readyz", response_model=Readiness)
async def readyz(resources: ResourcesDep, response: Response) -> Readiness:
    results = await asyncio.gather(*(check.run() for check in resources.health_checks))
    ok = all(r.ok for r in results)
    if not ok:
        response.status_code = 503
    return Readiness(
        status="ok" if ok else "degraded",
        checks=[
            CheckOut(name=r.name, ok=r.ok, latency_ms=r.latency_ms, error=r.error) for r in results
        ],
    )
