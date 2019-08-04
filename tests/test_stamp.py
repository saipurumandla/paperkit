import re
import shutil
import subprocess

import pytest
from PIL import Image, ImageChops
from PyPDF2 import PdfFileReader

from helpers import make_pdf
from paperkit import tools

needs_pdftoppm = pytest.mark.skipif(not shutil.which('pdftoppm'),
                                   reason='pdftoppm is not installed')



def picture(path):
    subprocess.check_call(['pdftoppm', '-r', '50', '-cropbox', '-singlefile', '-png', path, path])
    return Image.open(path + '.png').convert('L')


def changed_area(before, after):
    """Part of the page that the stamp covers, from 0 to 1."""
    first, second = picture(before), picture(after)
    assert first.size == second.size
    box = ImageChops.difference(first, second).getbbox()
    return [box[0] / first.width, box[1] / first.height,
            box[2] / first.width, box[3] / first.height]


def stamp_text(page, name='/Stamp1'):
    form = page['/Resources']['/XObject'][name].getObject()
    return bytes.fromhex(re.search(r'<(\w+)> Tj', form.getData().decode()).group(1)).decode('cp1252')


def test_watermark_on_every_page(tmpdir):
    pdf, out = make_pdf(tmpdir.join('a.pdf'), [300, 500]), str(tmpdir.join('out.pdf'))
    tools.watermark(pdf, out, '  Copy for\nAnna  € ')
    pages = PdfFileReader(out).pages
    assert [stamp_text(page) for page in pages] == ['Copy for Anna €', 'Copy for Anna €']
    assert [page.extractText().strip() for page in pages] == ['width 300', 'width 500']


@needs_pdftoppm
@pytest.mark.parametrize('angle', [90, 180, 270])
def test_turned_and_cropped_page(tmpdir, angle):
    pdf, turned, cropped, out = [str(tmpdir.join(name)) for name in 'abcd']
    make_pdf(pdf, [300])
    tools.rotate(pdf, turned, angle)
    tools.crop(turned, cropped, [20, 0, 0, 40])
    tools.watermark(cropped, out, 'Draft')
    left, top, right, bottom = changed_area(cropped, out)
    assert abs(left + right - 1) < 0.1
    assert abs(top + bottom - 1) < 0.1


def test_two_times(tmpdir):
    pdf, once, twice = [str(tmpdir.join(name)) for name in 'abc']
    tools.watermark(make_pdf(pdf, [300]), once, 'first')
    tools.watermark(once, twice, 'second')
    page = PdfFileReader(twice).getPage(0)
    assert [stamp_text(page, name) for name in ('/Stamp1', '/Stamp2')] == ['first', 'second']


@pytest.mark.parametrize('text', ['', ' \n', 'x' * 81, 'копия'])
def test_wrong_text(tmpdir, text):
    with pytest.raises(ValueError):
        tools.watermark(make_pdf(tmpdir.join('a.pdf'), [300]), str(tmpdir.join('out.pdf')), text)


def test_damaged(tmpdir):
    with open(make_pdf(tmpdir.join('a.pdf'), [300]), 'rb') as f:
        tmpdir.join('half.pdf').write_binary(f.read(400))
    with pytest.raises(ValueError) as e:
        tools.watermark(str(tmpdir.join('half.pdf')), str(tmpdir.join('out.pdf')), 'x')
    assert 'half.pdf, the file is damaged' in str(e.value)
