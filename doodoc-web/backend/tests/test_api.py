from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
def test_health(): assert c.get('/v1/health').json() == {'status': 'ok'}
def test_calc():
    r = c.post('/v1/tax/calculate', json={'revenue': 40000, 'expenses': 10000})
    assert r.status_code == 200 and r.json()['total'] == '4531.80'
def test_validation(): assert c.post('/v1/tax/calculate', json={'revenue': -1, 'expenses': 0}).status_code == 422
