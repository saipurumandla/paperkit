import shutil

import pytest
from PIL import Image

from helpers import make_pdf
from paperkit import tools
from paperkit.tools import jpg

needs_pdftoppm = pytest.mark.skipif(not shutil.which('pdftoppm'),
                                    reason='pdftoppm is not installed')


@needs_pdftoppm
def test_one_picture_for_every_page(tmpdir):
    pdf = make_pdf(tmpdir.join('a.pdf'), [72, 144])
    calls = []
    files = tools.pdf_to_jpg(pdf, str(tmpdir.join('out')), lambda *args: calls.append(args))
    sizes = [Image.open(f).size for f in files]
    assert [size[0] for size in sizes] == [150, 300]
    assert Image.open(files[0]).format == 'JPEG'
    assert calls == [(1, 2), (2, 2)]


def test_page_too_big(tmpdir, monkeypatch):
    monkeypatch.setattr(jpg, 'MAX_PIXELS', 1000)
    with pytest.raises(ValueError) as e:
        tools.pdf_to_jpg(make_pdf(tmpdir.join('a.pdf'), [72]), str(tmpdir.join('out')))
    assert 'page 1 is too big' in str(e.value)


def test_not_a_pdf(tmpdir):
    tmpdir.join('a.pdf').write('hello')
    with pytest.raises(ValueError):
        tools.pdf_to_jpg(str(tmpdir.join('a.pdf')), str(tmpdir.join('out')))
