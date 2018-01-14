import shutil

import pytest
from PIL import Image

from helpers import make_pdf
from paperkit import settings, tools
from paperkit.tools import common

needs_pdfimages = pytest.mark.skipif(not shutil.which('pdfimages'),
                                     reason='pdfimages is not installed')


@needs_pdfimages
def test_images_keep_their_size(tmpdir):
    for number, size in enumerate([(30, 40), (50, 20)]):
        Image.new('RGB', size, 'red').save(str(tmpdir.join('{}.jpg'.format(number))))
    pdf = str(tmpdir.join('in.pdf'))
    tools.images_to_pdf([str(tmpdir.join('0.jpg')), str(tmpdir.join('1.jpg'))], pdf, 'a4')
    files = tools.extract_images(pdf, str(tmpdir.join('out')))
    assert [Image.open(f).size for f in files] == [(30, 40), (50, 20)]


@needs_pdfimages
def test_pdf_without_images(tmpdir):
    pdf = make_pdf(tmpdir.join('a.pdf'), [101])
    with pytest.raises(ValueError) as e:
        tools.extract_images(pdf, str(tmpdir.join('out')))
    assert 'no images' in str(e.value)


@needs_pdfimages
def test_broken_pdf(tmpdir):
    bad = tmpdir.join('bad.pdf')
    bad.write('%PDF-1.4 nothing here')
    with pytest.raises(ValueError) as e:
        tools.extract_images(str(bad), str(tmpdir.join('out')))
    assert 'damaged' in str(e.value)


def test_program_is_missing(tmpdir):
    with pytest.raises(ValueError) as e:
        common.run_program(['no-such-program'], 'a.pdf')
    assert 'not installed' in str(e.value)


def test_program_too_slow(monkeypatch):
    monkeypatch.setattr(settings, 'PROGRAM_SECONDS', 0.1)
    with pytest.raises(ValueError) as e:
        common.run_program(['sleep', '5'], 'a.pdf')
    assert 'too long' in str(e.value)


def test_temp_files_stay_with_the_job(tmpdir):
    common.run_program(['sh', '-c', 'mktemp'], str(tmpdir.join('a.pdf')))
    assert len(tmpdir.listdir()) == 1
