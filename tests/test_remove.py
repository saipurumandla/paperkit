import pytest

from helpers import make_pdf, widths
from paperkit import tools


@pytest.fixture
def five(tmpdir):
    return make_pdf(tmpdir.join('five.pdf'), [301, 302, 303, 304, 305])


def test_remove_pages(tmpdir, five):
    out = str(tmpdir.join('out.pdf'))
    tools.remove(five, out, '1,3-4')
    assert widths(out) == [302, 305]


def test_remove_every_page(tmpdir, five):
    out = tmpdir.join('out.pdf')
    with pytest.raises(ValueError):
        tools.remove(five, str(out), '1-5')
    assert not out.check()


@pytest.mark.parametrize('text', ['', 'x', '0', '6', '3-1', '2-', '1,,2', '4-99999999999'])
def test_bad_page_ranges(text):
    with pytest.raises(ValueError):
        tools.parse_pages(text, 5)


def test_page_ranges():
    assert tools.parse_pages('1, 3-5,4', 5) == {1, 3, 4, 5}
