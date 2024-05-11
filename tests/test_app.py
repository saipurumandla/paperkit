import re
from urllib.parse import urljoin

import pytest

from paperkit import settings
from paperkit.catalog import TOOLS
from paperkit.routers import pages


def test_pages(client):
    assert 'Pdf tools' in client.get('/').text
    assert client.get('/rotate').status_code == 200
    r = client.get('/nothing')
    assert (r.status_code, 'Nothing here' in r.text) == (404, True)


def test_too_big_page(client, monkeypatch):
    monkeypatch.setattr(settings, 'MAX_MB', 0)
    r = client.post('/rotate', files={'files': ('a.pdf', b'x' * 99)})
    assert r.status_code == 413
    assert 'Files are too big' in r.text


def test_no_pages_with_foreign_scripts(client):
    for url in ['/docs', '/redoc', '/api/docs', '/api/redoc']:
        assert client.get(url).status_code == 404


def test_api_description(client):
    paths = client.get('/api/openapi.json').json()['paths']
    assert '/tools/{name}' in paths


def test_broken_page(client, monkeypatch):
    def broken(*args, **values):
        raise KeyError('oops')

    monkeypatch.setattr(pages, 'page', broken)
    r = client.get('/')
    assert r.status_code == 500
    assert 'went wrong' in r.text
    assert 'oops' not in r.text


@pytest.mark.parametrize('url', ['/', '/workflow'] + [tool.url for tool in TOOLS.values()])
def test_scripts_exist(client, url):
    waiting, seen = re.findall(r'(?:src|data-worker)="([^"]+)"', client.get(url).text), set()
    while waiting:
        path = waiting.pop()
        if path not in seen:
            seen.add(path)
            r = client.get(path)
            assert r.status_code == 200, path
            assert 'javascript' in r.headers['content-type']
            if '/static/js/' in path:
                waiting += [urljoin(path, name) for name in re.findall(r"from '([^']+)'", r.text)]
