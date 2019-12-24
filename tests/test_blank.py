import random
import shutil

import pytest
from PIL import Image, ImageDraw
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from helpers import widths
from paperkit import tools

needs_pdftoppm = pytest.mark.skipif(not shutil.which('pdftoppm'),
                                    reason='pdftoppm is not installed')


def empty_scan():
    """Gray paper with noise, dust and the dark edge of the scanner."""
    paper = Image.blend(Image.new('L', (1000, 1400), 235),
                        Image.effect_noise((1000, 1400), 60), 0.1)
    draw = ImageDraw.Draw(paper)
    draw.rectangle((0, 0, 25, 1400), fill=20)
    spots = random.Random(1)
    for _ in range(30):
        draw.point((spots.randrange(1000), spots.randrange(1400)), fill=60)
    return paper


def make_pages(path, texts):
    """Page n is 500 + n wide, so it is easy to see which ones are left."""
    page = canvas.Canvas(str(path))
    for number, text in enumerate(texts, 1):
        page.setPageSize((500 + number, 700))
        if text == 'scan':
            page.drawImage(ImageReader(empty_scan()), 0, 0, 500 + number, 700)
        else:
            page.setFont('Helvetica', 9)
            page.drawString(250, 50, text)
        page.showPage()
    page.save()
    return str(path)


@needs_pdftoppm
def test_drop_blank_pages(tmpdir):
    out, calls = str(tmpdir.join('out.pdf')), []
    pdf = make_pages(tmpdir.join('a.pdf'), ['hello', '', '3', 'scan', 'end'])
    assert tools.drop_blank_pages(pdf, out, lambda *args: calls.append(args)) == [2, 4]
    assert widths(out) == [501, 503, 505]
    assert calls[-1] == (5, 5)


@needs_pdftoppm
@pytest.mark.parametrize('texts,message', [
    (['a', 'b'], 'no blank page'),
    (['', 'scan'], 'every page'),
])
def test_nothing_to_drop(tmpdir, texts, message):
    with pytest.raises(ValueError) as e:
        tools.drop_blank_pages(make_pages(tmpdir.join('a.pdf'), texts),
                               str(tmpdir.join('out.pdf')))
    assert message in str(e.value)
    assert not tmpdir.join('out.pdf').check()


def test_not_a_pdf(tmpdir):
    tmpdir.join('a.pdf').write('hello')
    with pytest.raises(ValueError):
        tools.drop_blank_pages(str(tmpdir.join('a.pdf')), str(tmpdir.join('out.pdf')))
