import pytest
from fastapi.testclient import TestClient

from app.academy.lessons import LESSONS, TIER_ORDER
from app.main import app
from app.entitlements import current_tier as get_tier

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
        assert c.get('/v1/academy/lessons/making-tax-digital-itsa').status_code == 200   # all 9 lessons are in Plus
    finally:
        app.dependency_overrides.clear()


def test_every_lesson_is_complete():
    slugs = [x['slug'] for x in LESSONS]
    assert len(slugs) == len(set(slugs))
    for x in LESSONS:
        assert x['tier'] in TIER_ORDER and x['blocks'] and x['sources']
        assert all(s['url'].startswith('https://') for s in x['sources'])


def test_tax_to_grow_track_is_free_and_grouped():
    d = c.get('/v1/academy/lessons', params={'track': 'tax-to-grow'}).json()['lessons']
    assert len(d) >= 8 and all(x['track'] == 'tax-to-grow' and x['tier'] == 'free' and not x['locked'] for x in d)
    assert {x['group'] for x in d} == {'UK tax made simple', 'Tax refunds and your rights'}


def test_core_track_excludes_tax_to_grow_and_unfiltered_has_both():
    core = {x['slug'] for x in c.get('/v1/academy/lessons', params={'track': 'core'}).json()['lessons']}
    allx = {x['slug'] for x in c.get('/v1/academy/lessons').json()['lessons']}
    assert 'uk-tax-in-plain-english' not in core and 'sole-trader-tax-basics' in core and core < allx
    assert len(core) == 9


def test_tax_to_grow_article_readable_by_visitors_with_sources():
    d = c.get('/v1/academy/lessons/your-rights-and-deadlines').json()
    assert d['blocks'] and d['sources'] and d['reviewed']
    text = str(d['blocks'])
    assert '4 years' in text and '30 days' in text


def test_tax_to_grow_articles_carry_the_not_advice_note():
    for x in LESSONS:
        if x.get('track') == 'tax-to-grow':
            assert any('not tax, legal or financial advice' in b.get('text', '') for b in x['blocks']), x['slug']
