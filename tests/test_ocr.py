import os
import shutil
import subprocess
import time

import pytest
import reportlab
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from paperkit import tools
from paperkit.tools import common
from paperkit.tools.ocr import count_skipped

needs_tesseract = pytest.mark.skipif(not shutil.which('tesseract'),
                                     reason='tesseract is not installed')


FONT = os.path.join(os.path.dirname(reportlab.__file__), 'fonts', 'Vera.ttf')


def make_scan(path, texts, printed=()):
    page = canvas.Canvas(str(path), pagesize=(400, 200))
    for text in texts:
        font = ImageFont.truetype(FONT, 80)
        image = Image.new('L', (1600, 800), 255)
        ImageDraw.Draw(image).text((100, 300), text, font=font, fill=0)
        page.drawImage(ImageReader(image), 0, 0, 400, 200)
        if text in printed:
            page.drawString(20, 20, 'real text')
        page.showPage()
    page.save()
    return str(path)


def read_text(path):
    # one form feed after every page
    text = subprocess.check_output(['pdftotext', str(path), '-']).decode()
    return text.split('\f')[:-1]


@needs_tesseract
def test_text_of_scan(tmpdir, monkeypatch):
    def look_often(process):
        time.sleep(0.01)
        return process.poll() is not None
    # two pages can be ready before the first look
    monkeypatch.setattr(common, 'is_finished', look_often)
    calls = []
    out = str(tmpdir.join('out.pdf'))
    tools.ocr(make_scan(tmpdir.join('a.pdf'), ['Invoice from March', 'second page']), out,
              progress=lambda *args: calls.append(args))
    first, second = read_text(out)
    assert 'Invoice' in first
    assert 'second' in second
    assert all(0 <= done <= total == 2 for done, total in calls)
    assert max(calls) > (0, 2)


@needs_tesseract
def test_skip_pages_with_text(tmpdir):
    scan = make_scan(tmpdir.join('a.pdf'), ['Invoice', 'Letter'], printed=['Letter'])
    out = str(tmpdir.join('out.pdf'))
    tools.ocr(scan, out)
    first, second = read_text(out)
    assert 'Invoice' in first
    assert 'real text' in second
    assert 'Letter' not in second


@needs_tesseract
def test_file_with_text(tmpdir):
    scan = make_scan(tmpdir.join('a.pdf'), ['Invoice'], printed=['Invoice'])
    with pytest.raises(ValueError) as e:
        tools.ocr(scan, str(tmpdir.join('out.pdf')))
    assert 'no scanned page' in str(e.value)


def test_not_a_pdf(tmpdir):
    tmpdir.join('a.pdf').write('hello')
    with pytest.raises(ValueError):
        tools.ocr(str(tmpdir.join('a.pdf')), str(tmpdir.join('out.pdf')))


@needs_tesseract
def test_language_of_the_text(tmpdir):
    if 'deu' not in tools.ocr_languages():
        pytest.skip('german is not installed for tesseract')
    out = str(tmpdir.join('out.pdf'))
    tools.ocr(make_scan(tmpdir.join('a.pdf'), ['Größe für Müller']), out, 'deu')
    assert 'Müller' in read_text(out)[0]


def test_list_of_languages(monkeypatch):
    text = b'List of available languages (3):\neng\nosd\nchi_sim\nxyz\n'
    monkeypatch.setattr(subprocess, 'check_output', lambda *args, **options: text)
    tools.ocr_languages.cache_clear()
    names = list(tools.ocr_languages().items())
    tools.ocr_languages.cache_clear()
    assert names == [('chi_sim', 'Chinese, simplified'), ('eng', 'English'), ('xyz', 'xyz')]


def test_unknown_language(tmpdir):
    with pytest.raises(ValueError):
        tools.ocr(make_scan(tmpdir.join('a.pdf'), ['hello']), str(tmpdir.join('out.pdf')),
                  '../eng')


def test_count_skipped():
    text = 'hello [OCR skipped on page(s) 2-5] more [OCR skipped on page(s) 7]'
    assert count_skipped(text) == 5
