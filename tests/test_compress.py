import os
import shutil

import pytest
from PIL import Image

from helpers import make_pdf, widths
from paperkit import tools

needs_gs = pytest.mark.skipif(not shutil.which('gs'), reason='ghostscript is not installed')


@pytest.fixture
def scan(tmpdir):
    noise = Image.frombytes('RGB', (1200, 1600), os.urandom(1200 * 1600 * 3))
    noise.save(str(tmpdir.join('scan.jpg')), quality=95)
    pdf = str(tmpdir.join('scan.pdf'))
    tools.images_to_pdf([str(tmpdir.join('scan.jpg'))] * 2, pdf, 'a4')
    return pdf


@needs_gs
def test_scan_gets_smaller(tmpdir, scan):
    out = str(tmpdir.join('out.pdf'))
    tools.compress(scan, out)
    assert os.path.getsize(out) < os.path.getsize(scan)
    assert widths(out) == [595, 595]


@needs_gs
def test_stronger_level_is_smaller(tmpdir, scan):
    sizes = []
    for level in ['light', 'normal', 'strong']:
        out = str(tmpdir.join(level + '.pdf'))
        tools.compress(scan, out, level)
        sizes.append(os.path.getsize(out))
    assert sizes[0] > sizes[1] > sizes[2]


@needs_gs
def test_progress_counts_pages(tmpdir, scan):
    calls = []
    tools.compress(scan, str(tmpdir.join('out.pdf')),
                   progress=lambda done, total: calls.append((done, total)))
    assert calls
    assert all(0 <= done <= total == 2 for done, total in calls)


def test_unknown_level(tmpdir, scan):
    with pytest.raises(ValueError):
        tools.compress(scan, str(tmpdir.join('out.pdf')), 'extreme')


@needs_gs
def test_already_small(tmpdir):
    pdf = make_pdf(tmpdir.join('a.pdf'), [101])
    with pytest.raises(ValueError) as e:
        tools.compress(pdf, str(tmpdir.join('out.pdf')))
    assert 'not get smaller' in str(e.value)


def test_postscript_with_pdf_inside(tmpdir):
    with open(make_pdf(tmpdir.join('a.pdf'), [101]), 'rb') as f:
        data = f.read()
    trick = tmpdir.join('trick.pdf')
    trick.write_binary(b'%!PS\n' + data)
    with pytest.raises(ValueError):
        tools.compress(str(trick), str(tmpdir.join('out.pdf')))
