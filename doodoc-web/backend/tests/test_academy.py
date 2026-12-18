import pytest
from fastapi.testclient import TestClient

from app.academy.lessons import LESSONS, TIER_ORDER
from app.main import app
from app.membership import get_tier

c = TestClient(app)


def test_list_marks_paid_lessons_locked_for_visitors():
    d = c.get('/v1/academy/lessons').json()
    assert d['your_tier'] == 'free'
    locked = {x['slug']: x['locked'] for x in d['lessons']}
    assert locked['sole-trader-tax-basics'] is False and locked['allowable-expenses'] is True
    assert locked['making-tax-digital-itsa'] is True


def test_free_lesson_has_body_and_sources():
    d = c.get('/v1/academy/lessons/sole-trader-tax-basics').json()
    assert d['blocks'] and d['sources'] and d['reviewed']


def test_paid_lesson_body_is_never_sent_to_visitors():
    r = c.get('/v1/academy/lessons/allowable-expenses')
    assert r.status_code == 402 and 'blocks' not in r.text and r.json()['detail']['tier_required'] == 'standard'


def test_unknown_lesson_404():
    assert c.get('/v1/academy/lessons/nope').status_code == 404


@pytest.mark.parametrize('tier,expect', [('standard', 200), ('pro', 200)])
def test_members_unlock_by_tier(tier, expect):
    app.dependency_overrides[get_tier] = lambda: tier
    try:
        assert c.get('/v1/academy/lessons/allowable-expenses').status_code == expect
        pro = c.get('/v1/academy/lessons/making-tax-digital-itsa').status_code
        assert pro == (200 if tier == 'pro' else 402)
    finally:
        app.dependency_overrides.clear()


def test_every_lesson_is_complete():
    slugs = [x['slug'] for x in LESSONS]
    assert len(slugs) == len(set(slugs))
    for x in LESSONS:
        assert x['tier'] in TIER_ORDER and x['blocks'] and x['sources']
        assert all(s['url'].startswith('https://') for s in x['sources'])
