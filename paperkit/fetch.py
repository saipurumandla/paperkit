from urllib.parse import urlparse

import cairosvg.parser
from weasyprint import default_url_fetcher


def fetch(url):
    if urlparse(url).scheme.lower() not in ('http', 'https', 'data'):
        raise ValueError('only http and https addresses work')
    return default_url_fetcher(url)


def fetch_for_svg(url, resource_type):
    result = fetch(url)
    return result['string'] if 'string' in result else result['file_obj'].read()


# weasyprint dont give its fetcher to cairosvg, a svg could read local files
cairosvg.parser.fetch = fetch_for_svg
