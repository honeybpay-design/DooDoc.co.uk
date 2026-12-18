from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .ledger.api import router as ledger_router
from .tax_engine.sole_trader import calculate

app = FastAPI(title='DooDoc API', version='0.3.0')
app.include_router(ledger_router)

CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


@app.middleware('http')
async def security_headers(request: Request, call_next):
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
def tax_calc(r: Req):
    """Stateless estimate: nothing from the request is stored."""
    try:
        return _jsonable(calculate(r.revenue, r.expenses, r.tax_year))
    except KeyError as e:
        raise HTTPException(422, str(e))


# Built web app (see Dockerfile). Mounted last so /v1 routes win; absent in plain `uvicorn` dev runs.
_static = Path(__file__).parent / 'static'
if _static.is_dir():
    app.mount('/', StaticFiles(directory=_static, html=True), name='web')
