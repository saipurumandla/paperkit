import pytest
from helpers import make_pdf, widths

from paperkit import tools


@pytest.fixture
def five(tmpdir):
    return make_pdf(tmpdir.join('five.pdf'), [301, 302, 303, 304, 305])


def test_split_every_page(tmpdir, five):
    files = tools.split(five, str(tmpdir.join('out')))
    assert [widths(f) for f in files] == [[301], [302], [303], [304], [305]]


def test_split_every_two(tmpdir, five):
    files = tools.split(five, str(tmpdir.join('out')), every=2)
    assert [widths(f) for f in files] == [[301, 302], [303, 304], [305]]


def test_split_more_than_pages(tmpdir, five):
    files = tools.split(five, str(tmpdir.join('out')), every=9)
    assert [widths(f) for f in files] == [[301, 302, 303, 304, 305]]


def test_split_every_zero(tmpdir, five):
    with pytest.raises(ValueError):
        tools.split(five, str(tmpdir), every=0)
