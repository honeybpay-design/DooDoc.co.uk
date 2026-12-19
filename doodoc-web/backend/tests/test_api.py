from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)
def test_health(): assert c.get('/v1/health').json() == {'status': 'ok'}
def test_calc():
    r = c.post('/v1/tax/calculate', json={'revenue': 40000, 'expenses': 10000})
    assert r.status_code == 200 and r.json()['total'] == '4531.80'
def test_calc_regression_totals_through_the_api():
    assert c.post('/v1/tax/calculate', json={'revenue': 50000, 'expenses': 10000}).json()['total'] == '7131.80'
    d = c.post('/v1/tax/calculate', json={'revenue': 150000, 'expenses': 0}).json()
    assert d['personal_allowance'] == '0' and d['total'] == '57959.60'


def test_calc_loss_returns_zero_tax_with_loss_field():
    r = c.post('/v1/tax/calculate', json={'revenue': 8000, 'expenses': 12500.50})
    d = r.json()
    assert r.status_code == 200 and d['loss'] == '4500.50' and d['profit'] == '0' and d['total'] == '0.00'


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


def test_member_specific_and_api_responses_are_never_cacheable():
    for path in ('/v1/health', '/v1/billing/status', '/v1/academy/lessons', '/v1/academy/lessons/allowable-expenses'):
        assert c.get(path).headers['cache-control'] == 'no-store', path


def test_static_files_cache_policy(tmp_path, monkeypatch):
    from fastapi.staticfiles import StaticFiles
    from app import main
    (tmp_path / 'assets').mkdir()
    (tmp_path / 'assets' / 'app-abc123.js').write_text('x')
    (tmp_path / 'index.html').write_text('<html></html>')
    main.app.router.routes.insert(0, __import__('starlette.routing', fromlist=['Mount']).Mount(
        '/', app=StaticFiles(directory=tmp_path, html=True), name='tmpweb'))
    try:
        assert 'immutable' in c.get('/assets/app-abc123.js').headers['cache-control']
        assert c.get('/').headers['cache-control'] == 'no-cache'
    finally:
        main.app.router.routes.pop(0)


def test_gzip_compresses_large_responses():
    r = c.get('/v1/academy/lessons', headers={'Accept-Encoding': 'gzip'})
    assert r.headers.get('content-encoding') == 'gzip'


def _probe(env, path):
    """Import the app in a fresh interpreter with a given ENVIRONMENT and return the status of one GET."""
    import os, subprocess, sys
    code = ("from fastapi.testclient import TestClient; from app.main import app; "
            f"print(TestClient(app).get('{path}').status_code)")
    e = {k: v for k, v in os.environ.items() if k != 'ENVIRONMENT'}
    e.update({'UPDATES_POLL': '0', **({'ENVIRONMENT': env} if env is not None else {})})
    return subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, env=e, timeout=60).stdout.split()[-1]


def test_api_docs_exist_only_locally():
    assert _probe('local', '/docs') == '200' and _probe('local', '/openapi.json') == '200'
    for env in ('prod', 'stg', None):                      # unset counts as production
        assert _probe(env, '/docs') == '404' and _probe(env, '/openapi.json') == '404', env
