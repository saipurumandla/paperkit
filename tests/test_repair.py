import pytest
from PyPDF2 import PdfFileReader, PdfFileWriter

from helpers import make_pdf, widths
from paperkit import tools


@pytest.fixture
def data(tmpdir):
    with open(make_pdf(tmpdir.join('a.pdf'), [101, 102, 103]), 'rb') as f:
        return f.read()


def repair(tmpdir, data):
    tmpdir.join('broken.pdf').write_binary(data)
    tools.repair(str(tmpdir.join('broken.pdf')), str(tmpdir.join('out.pdf')))
    return widths(str(tmpdir.join('out.pdf')))


def test_wrong_object_table(tmpdir, data):
    start = data.index(b'startxref')
    assert repair(tmpdir, data[:start] + b'startxref\n9\n%%EOF\n') == [101, 102, 103]


def test_no_trailer(tmpdir, data):
    assert repair(tmpdir, data[:data.index(b'\nxref')]) == [101, 102, 103]


def test_file_cut_in_last_page(tmpdir, data):
    assert repair(tmpdir, data[:data.rindex(b'endstream') - 10]) == [101, 102, 103]


def test_no_page_list(tmpdir, data):
    for word in (b'/Catalog', b'/Pages'):
        data = data.replace(b'/Type ' + word, b'/Type /Xxxx')
    cut = data[:data.index(b'\nxref')]
    assert repair(tmpdir, cut) == [101, 102, 103]


def test_good_file(tmpdir, data):
    assert repair(tmpdir, data) == [101, 102, 103]


@pytest.mark.parametrize('size', [60, 300])
def test_nothing_left(tmpdir, data, size):
    with pytest.raises(ValueError) as e:
        repair(tmpdir, data[:size])
    assert str(e.value) == 'broken.pdf is too damaged, no page could be saved'
    assert not tmpdir.join('out.pdf').check()


def test_locked_file(tmpdir):
    writer = PdfFileWriter()
    writer.appendPagesFromReader(PdfFileReader(make_pdf(tmpdir.join('a.pdf'), [101])))
    writer.encrypt('blue7')
    with open(str(tmpdir.join('locked.pdf')), 'wb') as f:
        writer.write(f)
    with pytest.raises(ValueError) as e:
        tools.repair(str(tmpdir.join('locked.pdf')), str(tmpdir.join('out.pdf')))
    assert 'has a password' in str(e.value)
