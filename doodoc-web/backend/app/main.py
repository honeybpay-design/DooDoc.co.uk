from fastapi import FastAPI
from pydantic import BaseModel, Field

from .ledger.api import router as ledger_router
from .tax_engine.sole_trader import calculate

app = FastAPI(title='DooDoc API', version='0.2.0')
app.include_router(ledger_router)


class Req(BaseModel):
    revenue: float = Field(ge=0); expenses: float = Field(ge=0); tax_year: str = '2026/27'


@app.get('/v1/health')
def health(): return {'status': 'ok'}


@app.post('/v1/tax/calculate')
def tax_calc(r: Req):
    out = calculate(r.revenue, r.expenses, r.tax_year)
    return {k: (str(v) if not isinstance(v, (list, str)) else v) for k, v in out.items()}
