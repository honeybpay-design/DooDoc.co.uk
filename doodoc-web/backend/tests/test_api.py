from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
def test_health(): assert c.get('/v1/health').json() == {'status': 'ok'}
def test_calc():
    r = c.post('/v1/tax/calculate', json={'revenue': 40000, 'expenses': 10000})
    assert r.status_code == 200 and r.json()['total'] == '4531.80'
def test_validation(): assert c.post('/v1/tax/calculate', json={'revenue': -1, 'expenses': 0}).status_code == 422


def test_rate_limit_returns_429(monkeypatch):
    from app import main
    monkeypatch.setattr(main, 'calc_limiter', main.RateLimiter(limit=2, window_seconds=60))
    body = {'revenue': '1000', 'expenses': '0'}
    assert [c.post('/v1/tax/calculate', json=body).status_code for _ in range(3)] == [200, 200, 429]


def test_front_door_guard(monkeypatch):
    monkeypatch.setenv('FRONT_DOOR_ID', 'abc')
    assert c.get('/v1/health').status_code == 200                       # probes stay open
    assert c.post('/v1/tax/calculate', json={'revenue': '1', 'expenses': '0'}).status_code == 403
    ok = c.post('/v1/tax/calculate', json={'revenue': '1', 'expenses': '0'}, headers={'X-Azure-FDID': 'abc'})
    assert ok.status_code == 200
