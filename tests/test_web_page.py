import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from helpers import widths
from paperkit import fetch, tools


@pytest.fixture
def site(request):
    """Small web server, site.pages is path -> (type, body)."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            server.asked.append(self.path)
            if self.path not in server.pages:
                return self.send_error(404)
            kind, body = server.pages[self.path]
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.end_headers()
            self.wfile.write(body.encode('utf-8'))

        def log_message(self, *args):
            pass

    server = HTTPServer(('127.0.0.1', 0), Handler)
    server.pages = {}
    server.asked = []
    server.url = 'http://127.0.0.1:{}'.format(server.server_port)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    def stop():
        server.shutdown()
        server.server_close()
        thread.join()
    request.addfinalizer(stop)
    return server


def test_page_with_stylesheet(tmpdir, site):
    site.pages = {
        '/': ('text/html', '<link rel=stylesheet href=a.css><p>hello'),
        '/a.css': ('text/css', '@page { size: 300px 400px }'),
    }
    out = str(tmpdir.join('out.pdf'))
    tools.web_page_to_pdf(site.url + '/', out)
    assert widths(out) == [225]


def test_not_a_page(tmpdir, site):
    site.pages = {'/a.png': ('image/png', 'x')}
    for path in ['/a.png', '/missing']:
        with pytest.raises(ValueError):
            tools.web_page_to_pdf(site.url + path, str(tmpdir.join('out.pdf')))


@pytest.mark.parametrize('url', ['', 'file:///etc/passwd', 'ftp://example.com/', 'http://'])
def test_bad_address(tmpdir, url):
    with pytest.raises(ValueError):
        tools.web_page_to_pdf(url, str(tmpdir.join('out.pdf')))


def test_page_cant_read_local_files(tmpdir, site):
    tmpdir.join('a.css').write('@page { size: 100px 100px }')
    site.pages = {'/': ('text/html', '<link rel=stylesheet href="file://{}">'.format(
        tmpdir.join('a.css')))}
    out = str(tmpdir.join('out.pdf'))
    tools.web_page_to_pdf(site.url + '/', out)
    assert widths(out) == [595]


def test_svg_goes_through_our_fetch(tmpdir, site, monkeypatch):
    site.pages = {
        '/': ('text/html', '<img src=a.svg>'),
        '/a.svg': ('image/svg+xml',
                   '<svg xmlns="http://www.w3.org/2000/svg" width="50" height="50" '
                   'xmlns:xlink="http://www.w3.org/1999/xlink">'
                   '<image xlink:href="file:///etc/hostname" width="9" height="9"/></svg>'),
    }
    asked = []

    def refuse(url):
        asked.append(url)
        raise ValueError(url)
    real_fetch = fetch.fetch
    monkeypatch.setattr(fetch, 'fetch', refuse)
    monkeypatch.setattr(tools, 'fetch', real_fetch)
    tools.web_page_to_pdf(site.url + '/', str(tmpdir.join('out.pdf')))
    assert asked == ['file:///etc/hostname']


def test_fetch_refuses_files():
    with pytest.raises(ValueError):
        fetch.fetch_for_svg('file:///etc/hostname', 'image/*')
