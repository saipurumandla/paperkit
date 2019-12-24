import shutil

import pytest
from PyPDF2 import PdfFileReader
from reportlab.pdfgen import canvas

from paperkit import tools
from paperkit.tools.look import page_image
from paperkit.tools.straighten import find_angle

needs_pdftoppm = pytest.mark.skipif(not shutil.which('pdftoppm'),
                                    reason='pdftoppm is not installed')


def make_crooked(path, angles):
    page = canvas.Canvas(str(path), pagesize=(595, 842))
    for angle in angles:
        page.translate(297, 421)
        page.rotate(angle)
        page.setFont('Helvetica', 12)
        for line in range(30):
            page.drawString(-200, 250 - 16 * line, f'line {line} with some words of text in it')
        page.showPage()
    page.save()
    return str(path)


def angles(path, tmpdir):
    reader = PdfFileReader(path)
    return [find_angle(page_image(reader, path, number, str(tmpdir)))
            for number in range(1, reader.getNumPages() + 1)]


@needs_pdftoppm
def test_crooked_pages(tmpdir):
    pdf, out = make_crooked(tmpdir.join('a.pdf'), [0, 3, -7.5]), str(tmpdir.join('out.pdf'))
    calls = []
    assert angles(pdf, tmpdir) == pytest.approx([0, -3, 7.5], abs=0.2)
    tools.straighten(pdf, out, lambda *args: calls.append(args))
    assert angles(out, tmpdir) == [0, 0, 0]
    assert calls == [(1, 3), (2, 3), (3, 3)]
    assert 'line 7 with' in PdfFileReader(out).getPage(1).extractText()


@needs_pdftoppm
def test_page_that_is_turned_too(tmpdir):
    pdf, turned, out = [str(tmpdir.join(name)) for name in 'abc']
    tools.rotate(make_crooked(pdf, [4]), turned, 180)
    tools.straighten(turned, out)
    assert angles(out, tmpdir) == [0]


@needs_pdftoppm
@pytest.mark.parametrize('crooked', [[0], [40]])
def test_nothing_to_do(tmpdir, crooked):
    pdf = make_crooked(tmpdir.join('a.pdf'), crooked)
    with pytest.raises(ValueError) as e:
        tools.straighten(pdf, str(tmpdir.join('out.pdf')))
    assert 'no crooked page' in str(e.value)


def test_damaged(tmpdir):
    with open(make_crooked(tmpdir.join('a.pdf'), [3]), 'rb') as f:
        tmpdir.join('half.pdf').write_binary(f.read(400))
    with pytest.raises(ValueError) as e:
        tools.straighten(str(tmpdir.join('half.pdf')), str(tmpdir.join('out.pdf')))
    assert 'half.pdf, the file is damaged' in str(e.value)
