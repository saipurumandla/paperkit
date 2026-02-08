import pytest
from helpers import make_pdf
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.sign.fields import SigFieldSpec, append_signature_field
from test_jobs import work
from test_sign import key, letter, make_key, signature_picture  # noqa: F401

from paperkit import tools
from paperkit.checks import signatures
from paperkit.checks.signatures import check_signatures

PLACE = '2,10,10,60,20'


@pytest.fixture
def signed(tmpdir, letter, key):  # noqa: F811
    out = str(tmpdir.join('signed.pdf'))
    tools.sign(letter, out, key, 'blue7', reason='I agree')
    return out


def states(path):
    return [one.state for one in check_signatures(path).signatures]


def test_who_signed(signed):
    report = check_signatures(signed)
    assert len(report.signatures) == 1 and not report.empty and not report.stamps
    one = report.signatures[0]
    assert (one.state, one.name, one.reason) == ('same', 'Anna Smith', 'I agree')
    assert one.homemade and not one.expired and one.time and one.page is None


def test_second_signature(tmpdir, signed):
    out = str(tmpdir.join('two.pdf'))
    tools.sign(signed, out, make_key('Tom Weber'), 'blue7')
    assert states(out) == ['signed again', 'same']
    assert [one.name for one in check_signatures(out).signatures] == ['Anna Smith', 'Tom Weber']


def test_changed_byte(tmpdir, letter, key):  # noqa: F811
    out = tmpdir.join('signed.pdf')
    tools.sign(letter, str(out), key, 'blue7')
    old = out.read_binary()
    new = old.replace(b'0 0 300', b'0 0 301')
    assert old != new
    out.write_binary(new)
    assert states(str(out)) == ['changed']


def test_page_changed_later(signed):
    """The file is only longer, so the signed part itself is the same."""
    with open(signed, 'rb+') as f:
        writer = IncrementalPdfFileWriter(f)
        page = writer.root['/Pages']['/Kids'][0]
        stream = page['/Contents']
        stream._data = b'BT (other text) Tj ET'
        stream._encoded_data = None
        writer.mark_update(page.raw_get('/Contents'))
        writer.write_in_place()
    assert states(signed) == ['added']


def test_signature_for_a_part_of_the_file(signed):
    with open(signed, 'ab') as f:
        f.write(b'\n% one more line\n')
    assert states(signed) != ['same']


def test_empty_field(tmpdir, letter):  # noqa: F811
    with open(letter, 'rb+') as f:
        writer = IncrementalPdfFileWriter(f)
        append_signature_field(writer, SigFieldSpec('Tenant'))
        writer.write_in_place()
    report = check_signatures(letter)
    assert (report.signatures, report.empty) == ([], 1)


def test_name_is_only_text(client, queue, tmpdir, letter):  # noqa: F811
    out = str(tmpdir.join('signed.pdf'))
    tools.sign(letter, out, make_key('<b>Anna</b>\nSmith'), 'blue7')
    page = check(client, out)
    assert '<h2>&lt;b&gt;Anna&lt;/b&gt; Smith</h2>' in page
    assert 'The file was not changed after this signature.' in page
    assert 'anybody can write any name' in page and 'if the name is the real person' in page


def check(client, path):
    with open(path, 'rb') as f:
        r = client.post('/signatures', files={'files': ('a.pdf', f)})
    work()
    check.file = client.get(f'{r.url}/file').text
    return client.get(r.url).text


def test_no_signature(client, queue, letter):  # noqa: F811
    assert 'No signature found' in check(client, letter)
    assert check.file.startswith('No signature found.')


def test_every_state_has_a_sentence():
    names = ('SAME', 'SIGNED_AGAIN', 'ADDED', 'CHANGED', 'PART', 'UNKNOWN')
    assert {getattr(signatures, name) for name in names} == set(signatures.SENTENCES)


def test_picture_on_a_page(tmpdir, letter, key):  # noqa: F811
    out = str(tmpdir.join('signed.pdf'))
    tools.sign(letter, out, key, 'blue7', picture=signature_picture(), place=PLACE)
    assert check_signatures(out).signatures[0].page == 2


@pytest.mark.parametrize('data', [b'%PDF-1.4', b'hello'])
def test_damaged(tmpdir, data):
    path = tmpdir.join('a.pdf')
    path.write_binary(data)
    with pytest.raises(ValueError):
        check_signatures(str(path))


def test_locked(tmpdir):
    path, out = make_pdf(tmpdir.join('a.pdf'), [201]), str(tmpdir.join('out.pdf'))
    tools.add_password(path, out, 'blue7')
    with pytest.raises(ValueError, match='has a password'):
        check_signatures(out)
