import http.client
import ipaddress
import socket
import urllib.request
from urllib.parse import urlparse

import cairosvg.parser
from weasyprint import default_url_fetcher

TIMEOUT = 10
MAX_BYTES = 20 * 1024 * 1024
IPV6_INTERNET = ipaddress.ip_network('2000::/3')
IPV6_TUNNEL = ipaddress.ip_network('2002::/16')


def is_public(address):
    ip = ipaddress.ip_address(address.split('%')[0])
    if ip.version == 6:
        return ip in IPV6_INTERNET and ip not in IPV6_TUNNEL and not ip.is_private
    return ip.is_global and not ip.is_multicast


def connect(address, timeout, source_address=None):
    host, port = address
    found = [info[4][0] for info in socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)]
    if not all(is_public(ip) for ip in found):
        raise ValueError('only public addresses work')
    # use the checked ip, a second dns lookup could give another one
    for ip in found[:-1]:
        try:
            return socket.create_connection((ip, port), timeout)
        except OSError:
            pass
    return socket.create_connection((found[-1], port), timeout)


class HTTPConnection(http.client.HTTPConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = connect


class HTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._create_connection = connect


class HTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(HTTPConnection, req)


class HTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(HTTPSConnection, req)


# no build_opener here, it adds file, ftp and proxy
opener = urllib.request.OpenerDirector()
for handler in (HTTPHandler, HTTPSHandler, urllib.request.HTTPRedirectHandler,
                urllib.request.HTTPErrorProcessor, urllib.request.HTTPDefaultErrorHandler,
                urllib.request.UnknownHandler):
    opener.add_handler(handler())
opener.addheaders = [('User-Agent', 'paperkit')]


def fetch(url):
    scheme = urlparse(url).scheme.lower()
    if scheme == 'data':
        return default_url_fetcher(url)
    if scheme not in ('http', 'https'):
        raise ValueError('only http and https addresses work')
    with opener.open(url, timeout=TIMEOUT) as response:
        content = response.read(MAX_BYTES + 1)
        if len(content) > MAX_BYTES:
            raise ValueError('{} is too big'.format(url))
        return {
            'string': content,
            'mime_type': response.headers.get_content_type(),
            'encoding': response.headers.get_content_charset(),
            'redirected_url': response.geturl(),
        }


def fetch_for_svg(url, resource_type):
    return fetch(url)['string']


# weasyprint dont give its fetcher to cairosvg, a svg could read local files
cairosvg.parser.fetch = fetch_for_svg
