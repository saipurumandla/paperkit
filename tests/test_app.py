from paperkit import settings


def test_pages_come_from_flask(new_client):
    assert 'Pdf tools' in new_client.get('/').text
    assert new_client.get('/rotate').status_code == 200
    r = new_client.get('/nothing')
    assert (r.status_code, 'Nothing here' in r.text) == (404, True)


def test_too_big_page(new_client, monkeypatch):
    monkeypatch.setattr(settings, 'MAX_MB', 0)
    r = new_client.post('/rotate', files={'files': ('a.pdf', b'x' * 99)})
    assert r.status_code == 413
    assert 'Files are too big' in r.text


def test_no_pages_with_foreign_scripts(new_client):
    for url in ['/docs', '/redoc', '/api/docs', '/api/redoc']:
        assert new_client.get(url).status_code == 404


def test_api_description(new_client):
    paths = new_client.get('/api/openapi.json').json()['paths']
    assert '/tools/{name}' in paths
