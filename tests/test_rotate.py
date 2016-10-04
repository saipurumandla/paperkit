import pytest
from PyPDF2 import PdfFileReader

from helpers import make_pdf
from paperkit import tools


@pytest.fixture
def three(tmpdir):
    return make_pdf(tmpdir.join('three.pdf'), [101, 102, 103])


def angles(path):
    return [page.get('/Rotate', 0) % 360 for page in PdfFileReader(path).pages]


def test_rotate_all(tmpdir, three):
    out = str(tmpdir.join('out.pdf'))
    tools.rotate(three, out, 90)
    assert angles(out) == [90, 90, 90]


def test_rotate_some(tmpdir, three):
    out = str(tmpdir.join('out.pdf'))
    tools.rotate(three, out, 180, '1,3')
    assert angles(out) == [180, 0, 180]


def test_rotate_twice_adds_up(tmpdir, three):
    first = str(tmpdir.join('first.pdf'))
    out = str(tmpdir.join('out.pdf'))
    tools.rotate(three, first, 270)
    tools.rotate(first, out, 180)
    assert angles(out) == [90, 90, 90]


def test_rotate_missing_page(tmpdir, three):
    with pytest.raises(ValueError):
        tools.rotate(three, str(tmpdir.join('out.pdf')), 90, '4')
