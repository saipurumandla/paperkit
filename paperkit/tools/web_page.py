from PIL import ImageFile
from weasyprint import HTML

from paperkit.fetch import fetch

# weasyprint changes it for everybody, then broken photos get a gray half
ImageFile.LOAD_TRUNCATED_IMAGES = False


def web_page_to_pdf(url: str, output: str) -> None:
    url = url.strip()
    if '://' not in url:
        url = 'http://' + url
    try:
        result = fetch(url)
    except Exception:
        raise ValueError(f'can not open {url}')
    if result['mime_type'] not in ('text/html', 'application/xhtml+xml'):
        raise ValueError(f'{url} is not a web page')
    page = HTML(
        string=result['string'],
        encoding=result['encoding'],
        base_url=result['redirected_url'],
        url_fetcher=fetch,
    )
    try:
        page.write_pdf(output)
    except OSError:
        raise
    except Exception:
        # weasyprint give up on some big pages with an assert
        raise ValueError(f'can not make a pdf of {url}, the page is too complex')
