from typing import Optional

import fitz
from pdf2docx import Converter

from paperkit.tools.common import Progress, check_output, damaged, open_pdf, parse_pages


def has_text(name: str) -> bool:
    with fitz.open(name) as doc:
        return any(page.get_text().strip() for page in doc)


def pdf_to_word(name: str, output: str, pages: Optional[str] = None,
                progress: Optional[Progress] = None) -> None:
    check_output([name], output)
    total = len(open_pdf(name).pages)
    wanted = sorted(parse_pages(pages, total)) if pages else range(1, total + 1)
    try:
        if not has_text(name):
            raise ValueError('there is no text in this file, use ocr first')
        converter = Converter(name)
        # a page that fails must not be left out in silence
        settings = {**converter.default_settings, 'ignore_page_error': False,
                    # finds tables where normal lines stand under each other
                    'parse_stream_table': False}
        converter.load_pages(pages=[number - 1 for number in wanted]).parse_document(**settings)
        for done, number in enumerate(wanted, 1):
            converter.pages[number - 1].parse(**settings)
            if progress:
                progress(done, len(wanted))
        converter.make_docx(output, **settings)
        converter.close()
    except ValueError:
        raise
    except Exception:
        # pdf2docx can raise anything on a strange page
        raise damaged(name)
