import pytest
from PyPDF2 import PdfFileReader, PdfFileWriter

from helpers import make_pdf
from paperkit import tools
from paperkit.tools import common


@pytest.mark.parametrize('content', [b'', b'hello', b'\xff\xd8\xff\xe0 jpg'])
def test_not_a_pdf(tmpdir, content):
    bad = tmpdir.join('photo.pdf')
    bad.write_binary(content)
    with pytest.raises(ValueError) as e:
        tools.open_pdf(str(bad))
    assert str(e.value) == 'photo.pdf is not a pdf file'


def test_merge_names_the_bad_file(tmpdir):
    good = make_pdf(tmpdir.join('good.pdf'), [101])
    bad = tmpdir.join('bad.pdf')
    bad.write('not really')
    with pytest.raises(ValueError) as e:
        tools.merge([good, str(bad)], str(tmpdir.join('out.pdf')))
    assert 'bad.pdf' in str(e.value)


def test_half_a_pdf(tmpdir):
    good = make_pdf(tmpdir.join('good.pdf'), [101, 102])
    half = tmpdir.join('half.pdf')
    with open(good, 'rb') as f:
        data = f.read()
    half.write_binary(data[:len(data) // 2])
    with pytest.raises(ValueError) as e:
        tools.open_pdf(str(half))
    assert 'damaged' in str(e.value)


def test_pdf_with_password(tmpdir):
    writer = PdfFileWriter()
    writer.appendPagesFromReader(PdfFileReader(make_pdf(tmpdir.join('a.pdf'), [101])))
    writer.encrypt('secret')
    locked = str(tmpdir.join('locked.pdf'))
    common.save(writer, locked)
    with pytest.raises(ValueError) as e:
        tools.open_pdf(locked)
    assert 'password' in str(e.value)
