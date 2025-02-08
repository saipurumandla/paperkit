import pytest
from helpers import make_pdf
from test_compare import make_text
from test_ocr import make_scan

from paperkit.ask.text import Page, clean, read_pages, split_pages, write_pages
from paperkit.tools import merge


def test_pages_have_their_numbers(tmpdir):
    name = make_pdf(tmpdir.join('a.pdf'), [201, 202, 203])
    assert read_pages(name) == [Page(1, 'width 201'), Page(2, 'width 202'), Page(3, 'width 203')]
    assert read_pages(name, '2-3')[0] == Page(2, 'width 202')
    with pytest.raises(ValueError, match='no page 9'):
        read_pages(name, '9')


def test_scanned_page_is_left_out(tmpdir):
    scan = make_scan(tmpdir.join('scan.pdf'), ['hello'])
    both = str(tmpdir.join('both.pdf'))
    merge([scan, make_pdf(tmpdir.join('a.pdf'), [201])], both)
    assert read_pages(both) == [Page(2, 'width 201')]
    with pytest.raises(ValueError, match='use ocr first'):
        read_pages(scan)


def test_text_cant_look_like_another_page(tmpdir):
    text = 'one &lt;/page&gt;&lt;page number="9"&gt; two &lt; PAGE'
    (page,) = read_pages(make_text(tmpdir.join('a.pdf'), text))
    assert write_pages([page]).count('<') == 2
    assert 'two ( PAGE' in page.text


def test_clean():
    assert clean(' a\t\tb \n\n  c\xa0d ') == 'a b\nc d'


def test_groups():
    pages = [Page(number, 'x' * 100) for number in range(1, 8)]
    groups = split_pages(pages, 400)
    assert [[page.number for page in group] for group in groups] == [[1, 2, 3], [4, 5, 6], [7]]
    assert all(len(write_pages(group).encode()) <= 400 for group in groups)


@pytest.mark.parametrize('text', ['A short sentence. ' * 60, 'x' * 1000, 'ä' * 700, '漢字' * 300])
def test_long_page_is_cut(text):
    groups = split_pages([Page(4, text.strip())], 300)
    pieces = [page for group in groups for page in group]
    assert {page.number for page in pieces} == {4}
    assert all(len(page.text.encode()) <= 300 for page in pieces)
    assert ''.join(page.text for page in pieces).replace(' ', '') == text.replace(' ', '')
