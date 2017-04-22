import pytest
from PyPDF2 import PdfFileReader

from helpers import make_pdf
from paperkit import tools


@pytest.fixture
def two(tmpdir):
    return make_pdf(tmpdir.join('two.pdf'), [101, 102])


def test_needs_the_password(tmpdir, two):
    out = str(tmpdir.join('out.pdf'))
    tools.add_password(two, out, 'blue house 7')
    reader = PdfFileReader(out)
    assert reader.isEncrypted
    assert reader.decrypt('wrong') == 0
    assert reader.decrypt('blue house 7') != 0
    assert reader.getNumPages() == 2
    with open(out, 'rb') as f:
        assert b'width 101' not in f.read()


@pytest.mark.parametrize('password', ['', None, 'x' * 33, 'h\u00e4user', 'a\nb'])
def test_bad_passwords(tmpdir, two, password):
    with pytest.raises(ValueError):
        tools.add_password(two, str(tmpdir.join('out.pdf')), password)


def test_already_locked(tmpdir, two):
    out = str(tmpdir.join('out.pdf'))
    tools.add_password(two, out, 'secret')
    with pytest.raises(ValueError):
        tools.add_password(out, str(tmpdir.join('again.pdf')), 'secret')
