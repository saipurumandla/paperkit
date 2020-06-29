import pytest

from paperkit import jobs, limits, settings, web


@pytest.fixture
def limited(client, queue, monkeypatch):
    monkeypatch.setattr(settings, 'PER_MINUTE', 2)
    monkeypatch.setattr(limits.time, 'time', lambda: 600 * 60 + 15.5)
    return client


def statuses(client, url='/api/tools/rotate', times=3, **options):
    return [client.post(url, **options).status_code for _ in range(times)]


def test_limit(limited):
    assert statuses(limited) == [400, 400, 429]
    r = limited.post('/api/tools/rotate')
    assert r.headers['Retry-After'] == '45'
    assert b'wait 45 seconds' in r.data
    r = limited.post('/rotate')
    assert r.status_code == 429
    assert b'Wait 45 seconds' in r.data
    assert limited.get('/rotate').status_code == 200


def test_next_minute(limited, monkeypatch):
    assert statuses(limited) == [400, 400, 429]
    monkeypatch.setattr(limits.time, 'time', lambda: 601 * 60)
    assert statuses(limited, times=1) == [400]


def test_every_address_has_its_own_limit(limited):
    for address in ['10.0.0.1', '10.0.0.2']:
        assert statuses(limited, environ_base={'REMOTE_ADDR': address}) == [400, 400, 429]


def test_address_in_header_is_not_trusted(limited):
    found = [limited.post('/api/tools/rotate',
                          headers={'X-Forwarded-For': f'10.0.0.{i}'}).status_code
             for i in range(3)]
    assert found == [400, 400, 429]


def test_behind_one_proxy(limited, monkeypatch):
    fixed = web.ProxyFix(web.app.wsgi_app, x_for=1, x_proto=0)
    monkeypatch.setattr(web.app, 'wsgi_app', fixed)
    # the last address is from our proxy, the visitor can write the others
    for user in ['10.0.0.1', '10.0.0.2']:
        found = [limited.post('/api/tools/rotate',
                              headers={'X-Forwarded-For': f'1.1.1.{i}, {user}'}).status_code
                 for i in range(3)]
        assert found == [400, 400, 429]


@pytest.mark.parametrize('address,expected', [
    ('10.0.0.1', '10.0.0.1'),
    ('2001:db8:1:2:3:4:5:6', '2001:db8:1:2::/64'),
    ('', 'unknown'),
    ('10.0.0.1:key', 'unknown'),
    (None, 'unknown'),
])
def test_group(address, expected):
    assert limits.group(address) == expected


def test_no_limit(limited, monkeypatch):
    monkeypatch.setattr(settings, 'PER_MINUTE', 0)
    assert statuses(limited, times=5) == [400] * 5


def test_redis_is_down(limited, monkeypatch):
    monkeypatch.setattr(jobs, 'connection', jobs.StrictRedis(port=1))
    assert statuses(limited) == [400] * 3


def test_counter_goes_away(limited):
    statuses(limited, times=1)
    key = jobs.connection.keys('paperkit:limit:*')[0]
    assert 0 < jobs.connection.ttl(key) <= 120
