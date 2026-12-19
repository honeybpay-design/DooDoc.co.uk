from contextlib import asynccontextmanager
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import os

from .academy.api import router as academy_router
from . import logsafe, membership, origin, telemetry
from .accounts.api import router as accounts_router
from .accounts.data import router as account_data_router
from .invoices.api import router as invoices_router
from .billing import reminders
from .billing.api import router as billing_router
from .config import is_local_environment, public_origin
from .ledger.api import router as ledger_router
from .ratelimit import RateLimiter, client_ip
from .updates import worker as updates_worker
from .updates.api import router as updates_router
from .tax_engine.sole_trader import calculate

@asynccontextmanager
async def lifespan(_: FastAPI):
    logsafe.install()  # after uvicorn has set up its loggers
    tasks = [updates_worker.start(),  # polls GOV.UK for new announcements; None when UPDATES_POLL=0
             reminders.start(membership.get_gateway)]  # renewal reminders; idle unless billing and email are configured
    yield
    for task in tasks:
        if task:
            task.cancel()


# Interactive API docs and the OpenAPI schema (which lists every route, including unfinished ones) are for local
# development only. They also load scripts from a CDN, which our CSP does not allow.
telemetry.configure()  # must run before the FastAPI app is created so requests are instrumented
_docs = {} if is_local_environment() else {'docs_url': None, 'redoc_url': None, 'openapi_url': None}
app = FastAPI(title='DooDoc API', version='0.6.0', lifespan=lifespan, **_docs)
app.add_middleware(GZipMiddleware, minimum_size=500)
app.include_router(ledger_router)
app.include_router(academy_router)
app.include_router(accounts_router)
app.include_router(account_data_router)
app.include_router(billing_router)
app.include_router(invoices_router)
app.include_router(updates_router)

CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


calc_limiter = RateLimiter(limit=30, window_seconds=60)


def _limit_calc(request: Request) -> None:
    calc_limiter.check(client_ip(request))


def path_is_cookie_api(path: str) -> bool:
    return path.startswith('/v1') and not path.startswith('/v1/webhooks/')   # the Stripe webhook is signed, not cookie-authenticated


def same_origin(request: Request) -> bool:
    """CSRF guard for state-changing requests made with the session cookie. SameSite=Lax already stops cross-site POSTs;
    this also refuses any browser request whose Origin is not our own site (apex or www)."""
    sent, ours = request.headers.get('origin'), public_origin()
    if not sent or not ours:
        return True   # not a browser cross-site request (browsers always send Origin on those), or origin not configured
    host = ours.split('://', 1)[1]
    allowed = {ours, ours.replace(host, host[4:] if host.startswith('www.') else 'www.' + host)}
    return sent.rstrip('/') in allowed


@app.middleware('http')
async def security_headers(request: Request, call_next):
    # Optional guard: when FRONT_DOOR_ID is set, only traffic that came through our Front Door (and so
    # through the WAF) is served. /v1/health stays open for platform probes.
    fd = os.environ.get('FRONT_DOOR_ID')
    if fd and request.url.path != '/v1/health' and request.headers.get('x-azure-fdid') != fd:
        return JSONResponse({'detail': 'Forbidden'}, status_code=403)
    # Origin lock: see app/origin.py. Off unless ORIGIN_SECRET is set.
    lock = origin.check(request.headers)
    if lock is not None and lock != 'ok' and origin.enforcing() and request.url.path != '/v1/health':
        origin.warn_rejected(lock)
        return JSONResponse({'detail': 'Forbidden'}, status_code=403)
    if request.method not in ('GET', 'HEAD', 'OPTIONS') and path_is_cookie_api(request.url.path) and not same_origin(request):
        return JSONResponse({'detail': 'Forbidden'}, status_code=403)
    resp = await call_next(request)
    if lock is not None and not origin.enforcing():
        resp.headers['X-Origin-Check'] = lock  # report mode: lets a rollout see that Front Door adds the header
    resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
    resp.headers.setdefault('Referrer-Policy', 'no-referrer')
    resp.headers.setdefault('Strict-Transport-Security', 'max-age=31536000')
    resp.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=(), payment=()')
    path = request.url.path
    if path.startswith('/v1'):
        # Answers depend on who is asking (session cookie) and must never sit in a shared cache, such as
        # Front Door, where a paid lesson could be served to a free visitor.
        resp.headers.setdefault('Cache-Control', 'no-store')
    elif path.startswith('/assets/'):
        resp.headers.setdefault('Cache-Control', 'public, max-age=31536000, immutable')  # content-hashed file names
    else:
        resp.headers.setdefault('Cache-Control', 'no-cache')  # index.html etc.: always revalidate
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
