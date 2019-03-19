import shutil
import subprocess

import pytest
from PIL import Image
from PyPDF2 import PdfFileReader
from reportlab.pdfgen import canvas

from helpers import make_pdf
from paperkit import tools


def make_colored(path):
    """Every side of the page has a 10 mm line in its own color."""
    c = canvas.Canvas(path, pagesize=(300, 400))
    w = 72 / 2.54
    for color, x, y, width, height in [('red', 0, 400 - w, 300, w), ('green', 300 - w, 0, w, 400),
                                       ('blue', 0, 0, 300, w), ('black', 0, 0, w, 400)]:
        c.setFillColor(color)
        c.rect(x, y, width, height, stroke=0, fill=1)
    c.showPage()
    c.save()
    return path


def boxes(path):
    return [[round(float(x)) for x in page.cropBox] for page in PdfFileReader(path).pages]


def test_crop_some_pages(tmpdir):
    out = str(tmpdir.join('out.pdf'))
    tools.crop(make_pdf(tmpdir.join('a.pdf'), [200, 300]), out, [25.4, 0, 12.7, 25.4], '2')
    assert boxes(out) == [[0, 0, 200, 400], [72, 36, 300, 328]]


def test_crop_two_times(tmpdir):
    first, second = str(tmpdir.join('1.pdf')), str(tmpdir.join('2.pdf'))
    tools.crop(make_pdf(tmpdir.join('a.pdf'), [200]), first, [0, 0, 0, 25.4])
    tools.crop(first, second, [0, 25.4, 0, 0])
    assert boxes(second) == [[72, 0, 128, 400]]


@pytest.mark.skipif(not shutil.which('pdftoppm'), reason='pdftoppm is not installed')
@pytest.mark.parametrize('angle', [0, 90, 180, 270])
def test_sides_of_turned_page(tmpdir, angle):
    source, out = make_colored(str(tmpdir.join('a.pdf'))), str(tmpdir.join('out.pdf'))
    if angle:
        tools.rotate(source, str(tmpdir.join('turned.pdf')), angle)
        source = str(tmpdir.join('turned.pdf'))
    tools.crop(source, out, [10, 0, 0, 0])

    def top_color(path):
        root = path + '-image'
        subprocess.check_call(['pdftoppm', '-cropbox', '-singlefile', '-png', path, root])
        image = Image.open(root + '.png').convert('RGB')
        return image.getpixel((image.width // 2, 5))
    assert top_color(source) != (255, 255, 255)
    assert top_color(out) == (255, 255, 255)


@pytest.mark.parametrize('margins', [[0, 0, 0, 0], [-1, 0, 0, 0], [0, 40, 0, 40],
                                     [float('nan'), 1, 1, 1]])
def test_wrong_margins(tmpdir, margins):
    with pytest.raises(ValueError):
        tools.crop(make_pdf(tmpdir.join('a.pdf'), [200]), str(tmpdir.join('out.pdf')), margins)
