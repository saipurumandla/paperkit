import json


def answer(response):
    return json.loads(response.data.decode())


def test_wrong_method(client):
    r = client.get('/api/tools/rotate')
    assert r.status_code == 405
    assert answer(r) == {'error': 'GET does not work here'}
