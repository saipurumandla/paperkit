import logging

import pytest
from docx import Document
from helpers import make_pdf
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table
from test_ocr import make_scan

from paperkit import log, tools
from paperkit.tools import word


def make_letter(path):
    rows = [['Item', 'Price'], ['Chair', '49.90'], ['Table', '120.00']]
    styles = getSampleStyleSheet()
    SimpleDocTemplate(str(path)).build(
        [
            Paragraph('Offer for Anna', styles['Title']),
            Paragraph('We can deliver next week.', styles['Normal']),
            Table(rows, style=[('GRID', (0, 0), (-1, -1), 1, colors.black)]),
        ]
    )
    return str(path)


def test_text_and_table(tmpdir):
    out = str(tmpdir.join('out.docx'))
    tools.pdf_to_word(make_letter(tmpdir.join('a.pdf')), out)
    document = Document(out)
    text = ' '.join(paragraph.text for paragraph in document.paragraphs)
    assert 'Offer for Anna' in text and 'We can deliver next week.' in text
    rows = [[cell.text.strip() for cell in row.cells] for row in document.tables[0].rows]
    assert rows == [['Item', 'Price'], ['Chair', '49.90'], ['Table', '120.00']]


def test_only_some_pages(tmpdir):
    out, seen = str(tmpdir.join('out.docx')), []
    tools.pdf_to_word(
        make_pdf(tmpdir.join('a.pdf'), [201, 202, 203]), out, '1,3', lambda *done: seen.append(done)
    )
    text = ' '.join(paragraph.text for paragraph in Document(out).paragraphs)
    assert ('201' in text, '202' in text, '203' in text) == (True, False, True)
    assert seen == [(1, 2), (2, 2)]


def test_after_page_numbers(tmpdir):
    numbered, out = str(tmpdir.join('b.pdf')), str(tmpdir.join('out.docx'))
    tools.add_page_numbers(make_pdf(tmpdir.join('a.pdf'), [201, 202]), numbered)
    tools.pdf_to_word(numbered, out)
    assert 'width 202' in ' '.join(paragraph.text for paragraph in Document(out).paragraphs)


def test_scan_has_no_text(tmpdir):
    scan = make_scan(tmpdir.join('a.pdf'), ['hello'])
    with pytest.raises(ValueError, match='use ocr first'):
        tools.pdf_to_word(scan, str(tmpdir.join('out.docx')))


def test_broken_page_is_an_error(tmpdir, monkeypatch):
    def broken(*args, **settings):
        raise IndexError('oops')

    monkeypatch.setattr('pdf2docx.page.Page.Page.parse', broken)
    out = tmpdir.join('out.docx')
    with pytest.raises(ValueError, match='damaged'):
        word.pdf_to_word(make_pdf(tmpdir.join('a.pdf'), [201]), str(out))
    assert not out.check()


def test_no_file_names_in_the_log(tmpdir, capfd):
    log.setup()
    tools.pdf_to_word(make_pdf(tmpdir.join('bills.pdf'), [201]), str(tmpdir.join('out.docx')))
    logging.getLogger('paperkit').info('still here')
    err = capfd.readouterr().err
    assert 'still here' in err and 'bills' not in err and 'Page' not in err
