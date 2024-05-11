import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from helpers import widths

from paperkit import fetch, tools
from paperkit.tools import web_page


@pytest.fixture
def site(request, monkeypatch):
    """Small web server, site.pages is path -> (type, body)."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            server.asked.append(self.path)
            if self.path not in server.pages:
                return self.send_error(404)
            kind, body = server.pages[self.path]
            if kind == 'redirect':
                self.send_response(302)
                self.send_header('Location', body)
                return self.end_headers()
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.end_headers()
            self.wfile.write(body.encode('utf-8'))

        def log_message(self, *args):
            pass

    # only this one counts as public, 127.0.0.2 is the private neighbour
    monkeypatch.setattr(fetch, 'is_public', lambda ip: ip == '127.0.0.1')
    server = HTTPServer(('', 0), Handler)
    server.pages = {}
    server.asked = []
    server.url = f'http://127.0.0.1:{server.server_port}'
    server.private = f'http://127.0.0.2:{server.server_port}'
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
    site.pages = {
        '/': ('text/html', '<link rel=stylesheet href="file://{}">'.format(tmpdir.join('a.css')))
    }
    out = str(tmpdir.join('out.pdf'))
    tools.web_page_to_pdf(site.url + '/', out)
    assert widths(out) == [595]


def test_svg_goes_through_our_fetch(tmpdir, site, monkeypatch):
    site.pages = {
        '/': ('text/html', '<img src=a.svg>'),
        '/a.svg': (
            'image/svg+xml',
            '<svg xmlns="http://www.w3.org/2000/svg" width="50" height="50" '
            'xmlns:xlink="http://www.w3.org/1999/xlink">'
            '<image xlink:href="file:///etc/hostname" width="9" height="9"/></svg>',
        ),
    }
    asked = []

    def watched(url):
        asked.append(url)
        return fetch.fetch(url)

    monkeypatch.setattr(web_page, 'fetch', watched)
    tools.web_page_to_pdf(site.url + '/', str(tmpdir.join('out.pdf')))
    assert asked == [site.url + '/', site.url + '/a.svg', 'file:///etc/hostname']


def test_fetch_refuses_files():
    with pytest.raises(ValueError):
        fetch.fetch('file:///etc/hostname')


@pytest.mark.parametrize(
    'ip',
    [
        '127.0.0.1',
        '10.1.2.3',
        '172.16.0.1',
        '192.168.1.1',
        '169.254.169.254',
        '100.64.0.1',
        '0.0.0.0',
        '224.0.0.1',
        '::1',
        '::',
        'fe80::1%eth0',
        'fd00::1',
        'ff02::1',
        '::ffff:192.168.1.1',
        '::127.0.0.1',
        '64:ff9b::7f00:1',
        '2002:7f00:1::1',
    ],
)
def test_private_addresses(ip):
    assert not fetch.is_public(ip)


@pytest.mark.parametrize('ip', ['8.8.8.8', '93.184.216.34', '2001:4860:4860::8888'])
def test_public_addresses(ip):
    assert fetch.is_public(ip)


@pytest.mark.parametrize(
    'url',
    [
        'http://localhost/',
        'http://127.0.0.1:5000/',
        'http://2130706433/',
        'http://0x7f.1/',
        'http://[::1]/',
        'http://[::ffff:127.0.0.1]/',
        'http://192.168.1.1/',
        'https://169.254.169.254/latest/meta-data/',
    ],
)
def test_private_page_is_refused(tmpdir, monkeypatch, url):
    def no_connection(*args):
        raise AssertionError('it tried to connect')

    monkeypatch.setattr(fetch.socket, 'create_connection', no_connection)
    with pytest.raises(ValueError) as e:
        fetch.fetch(url)
    assert 'public' in str(e.value)


def test_redirect_to_private(tmpdir, site):
    site.pages = {
        '/go': ('redirect', site.private + '/secret'),
        '/file': ('redirect', 'file:///etc/hostname'),
        '/ftp': ('redirect', 'ftp://127.0.0.2/secret'),
        '/secret': ('text/html', 'secret'),
    }
    for path in ['/go', '/file', '/ftp']:
        with pytest.raises(ValueError):
            tools.web_page_to_pdf(site.url + path, str(tmpdir.join('out.pdf')))
    assert '/secret' not in site.asked


def test_redirect_to_public(tmpdir, site):
    site.pages = {'/go': ('redirect', '/a'), '/a': ('text/html', 'hello')}
    tools.web_page_to_pdf(site.url + '/go', str(tmpdir.join('out.pdf')))
    assert site.asked == ['/go', '/a']


def test_page_cant_load_private_parts(tmpdir, site):
    bad = site.private
    site.pages = {
        '/': (
            'text/html',
            f'<link rel=stylesheet href={bad}/1><style>@import "{bad}/2"; '
            f'body {{ background: url({bad}/3) }}</style><img src={bad}/4>'
            f'<img src=a.svg><img src=go><object data={bad}/6></object>',
        ),
        '/go': ('redirect', bad + '/5'),
        '/a.svg': (
            'image/svg+xml',
            '<svg xmlns="http://www.w3.org/2000/svg" width="50" height="50" '
            'xmlns:xlink="http://www.w3.org/1999/xlink">'
            f'<image xlink:href="{bad}/7" width="9" height="9"/></svg>',
        ),
    }
    tools.web_page_to_pdf(site.url + '/', str(tmpdir.join('out.pdf')))
    assert sorted(site.asked) == ['/', '/a.svg', '/go']


def test_page_too_big(tmpdir, site, monkeypatch):
    monkeypatch.setattr(fetch, 'MAX_BYTES', 10)
    site.pages = {'/': ('text/html', 'hello world')}
    with pytest.raises(ValueError):
        tools.web_page_to_pdf(site.url + '/', str(tmpdir.join('out.pdf')))
