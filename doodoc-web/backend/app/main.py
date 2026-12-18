from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import os

from .academy.api import router as academy_router
from .billing.api import router as billing_router
from .ledger.api import router as ledger_router
from .ratelimit import RateLimiter, client_ip
from .tax_engine.sole_trader import calculate

app = FastAPI(title='DooDoc API', version='0.5.0')
app.include_router(ledger_router)
app.include_router(academy_router)
app.include_router(billing_router)

CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


calc_limiter = RateLimiter(limit=30, window_seconds=60)


def _limit_calc(request: Request) -> None:
    calc_limiter.check(client_ip(request))


@app.middleware('http')
async def security_headers(request: Request, call_next):
    # Optional guard: when FRONT_DOOR_ID is set, only traffic that came through our Front Door (and so
    # through the WAF) is served. /v1/health stays open for platform probes.
    fd = os.environ.get('FRONT_DOOR_ID')
    if fd and request.url.path != '/v1/health' and request.headers.get('x-azure-fdid') != fd:
        return JSONResponse({'detail': 'Forbidden'}, status_code=403)
    resp = await call_next(request)
    resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
    resp.headers.setdefault('Referrer-Policy', 'no-referrer')
    resp.headers.setdefault('Strict-Transport-Security', 'max-age=31536000')
    if not request.url.path.startswith(('/docs', '/redoc', '/openapi')):
        resp.headers.setdefault('Content-Security-Policy', CSP)
    return resp


class Req(BaseModel):
    revenue: Decimal = Field(ge=0, le=Decimal('100000000'), max_digits=12, decimal_places=2)
    expenses: Decimal = Field(ge=0, le=Decimal('100000000'), max_digits=12, decimal_places=2)
    tax_year: Literal['2026/27'] = '2026/27'


def _jsonable(v: Any) -> Any:
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, dict):
        return {k: _jsonable(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_jsonable(x) for x in v]
    return v


@app.get('/v1/health')
def health(): return {'status': 'ok'}


@app.post('/v1/tax/calculate')
def tax_calc(r: Req, _rl: None = Depends(_limit_calc)):
    """Stateless estimate: nothing from the request is stored."""
    try:
        return _jsonable(calculate(r.revenue, r.expenses, r.tax_year))
    except KeyError as e:
        raise HTTPException(422, str(e))


# Built web app (see Dockerfile). Mounted last so /v1 routes win; absent in plain `uvicorn` dev runs.
_static = Path(__file__).parent / 'static'
if _static.is_dir():
    app.mount('/', StaticFiles(directory=_static, html=True), name='web')
