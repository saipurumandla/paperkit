import datetime
import os
import subprocess
from io import BytesIO

import pikepdf
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from helpers import make_pdf
from PIL import Image
from pyhanko.pdf_utils.reader import PdfFileReader
from pyhanko.sign.validation import validate_pdf_signature

from paperkit import tools


def make_key(name='Anna Smith', password=b'blue7'):
    key = rsa.generate_private_key(65537, 2048)
    who = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])
    now = datetime.datetime.utcnow()
    usage = x509.KeyUsage(True, True, False, False, False, False, False, False, False)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(who)
        .issuer_name(who)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=30))
        .add_extension(usage, critical=True)
        .sign(key, hashes.SHA256())
    )
    lock = (
        serialization.BestAvailableEncryption(password)
        if password
        else serialization.NoEncryption()
    )
    return pkcs12.serialize_key_and_certificates(b'me', key, certificate, None, lock)


@pytest.fixture(scope='module')
def key():
    return make_key()


@pytest.fixture
def letter(tmpdir):
    return make_pdf(tmpdir.join('a.pdf'), [300, 301])


def signatures(path):
    """Name, reason, and if the file is still the same, for every signature."""
    with open(path, 'rb') as f:
        found = []
        for signature in PdfFileReader(f).embedded_signatures:
            status = validate_pdf_signature(signature)
            found.append(
                (
                    status.signing_cert.subject.native['common_name'],
                    signature.sig_object.get('/Reason'),
                    status.intact and status.valid,
                )
            )
        return found


def test_sign(tmpdir, letter, key):
    out = str(tmpdir.join('out.pdf'))
    tools.sign(letter, out, key, 'blue7', ' I  agree ')
    assert signatures(out) == [('Anna Smith', 'I agree', True)]
    assert len(tools.open_pdf(out).pages) == 2


def test_changed_file_is_seen(tmpdir, letter, key):
    out = str(tmpdir.join('out.pdf'))
    tools.sign(letter, out, key, 'blue7')
    with open(out, 'r+b') as f:
        data = f.read()
        f.seek(data.index(b'301'))
        f.write(b'999')
    assert signatures(out) == [('Anna Smith', None, False)]


def test_second_signature_keeps_the_first(tmpdir, letter, key):
    first, second = str(tmpdir.join('one.pdf')), str(tmpdir.join('two.pdf'))
    tools.sign(letter, first, key, 'blue7')
    tools.sign(first, second, make_key('Ben Ode', b''))
    assert signatures(second) == [('Anna Smith', None, True), ('Ben Ode', None, True)]


@pytest.mark.parametrize(
    'data,password,error',
    [
        (None, 'red', 'wrong password'),
        (None, '', 'wrong password'),
        (b'hello', '', 'not a .p12'),
        (b'', '', 'choose your key'),
    ],
)
def test_bad_key(tmpdir, letter, key, data, password, error):
    with pytest.raises(ValueError, match=error):
        tools.sign(letter, str(tmpdir.join('out.pdf')), key if data is None else data, password)


def test_sign_page_does_not_keep_the_key(client, folder, tmpdir, letter, key):
    def send(**fields):
        with open(letter, 'rb') as f:
            return client.post('/sign', data=fields, files=[('files', ('a.pdf', f)), ('key', key)])

    r = send(password='blue7')
    assert r.status_code == 200
    tmpdir.join('out.pdf').write_binary(r.content)
    assert signatures(str(tmpdir.join('out.pdf')))[0][2]
    r = send(password='secret9', reason='<b>')
    assert (r.status_code, 'wrong password' in r.text) == (400, True)
    assert 'secret9' not in r.text and '<b>' not in r.text
    for place, _, names in os.walk(folder):
        for name in names:
            with open(os.path.join(place, name), 'rb') as f:
                assert key[:200] not in f.read()


def test_big_key_file(client, letter):
    with open(letter, 'rb') as f:
        r = client.post('/api/tools/sign', files=[('files', ('a.pdf', f)), ('key', b'x' * 1000000)])
    assert (r.status_code, r.json()) == (400, {'error': 'the key file is too big'})


def test_other_files_in_api(client, letter):
    with open(letter, 'rb') as f:
        r = client.post('/api/tools/rotate', files=[('files', ('a.pdf', f)), ('key', b'x')])
    assert r.status_code == 400


def signature_picture(size=(120, 40)):
    picture = Image.new('RGBA', size, (0, 0, 0, 0))
    # left half blue, right half red
    picture.paste((0, 0, 200, 255), (0, 0, size[0] // 2, size[1]))
    picture.paste((200, 0, 0, 255), (size[0] // 2, 0, size[0], size[1]))
    data = BytesIO()
    picture.save(data, 'PNG')
    return data.getvalue()


def colors_at(path, *points):
    png = subprocess.run(
        ['pdftoppm', '-png', '-r', '72', '-singlefile', path], stdout=subprocess.PIPE
    ).stdout
    picture = Image.open(BytesIO(png)).convert('RGB')
    return [
        ''.join(name for name, value in zip('rgb', picture.getpixel(point)) if value > 150)
        for point in points
    ]


@pytest.mark.parametrize('with_key', [True, False])
@pytest.mark.parametrize('turn', [0, 90, 180, 270])
def test_picture_on_the_page(tmpdir, letter, key, turn, with_key):
    with pikepdf.open(letter, allow_overwriting_input=True) as pdf:
        pdf.pages[0].Rotate = turn
        pdf.save(letter)
    out = str(tmpdir.join('out.pdf'))
    # 30 to 150 and 50 to 90 in points
    place = ','.join(['1'] + [f'{value * 25.4 / 72:.3f}' for value in (30, 50, 120, 40)])
    tools.sign(
        letter, out, key if with_key else b'', 'blue7', picture=signature_picture(), place=place
    )
    assert colors_at(out, (40, 70), (140, 70), (40, 95), (155, 70)) == ['b', 'r', 'rgb', 'rgb']
    assert [found[2] for found in signatures(out)] == ([True] if with_key else [])


def test_picture_keeps_its_shape(tmpdir, letter):
    out = str(tmpdir.join('out.pdf'))
    tools.sign(letter, out, picture=signature_picture((40, 40)), place='1,10,10,60,20')
    # in the middle of the box
    assert colors_at(out, (40, 56), (105, 56), (120, 56), (190, 56)) == ['rgb', 'b', 'r', 'rgb']


def test_picture_breaks_no_signature(tmpdir, letter, key):
    first, out = str(tmpdir.join('one.pdf')), str(tmpdir.join('out.pdf'))
    tools.sign(letter, first, key, 'blue7', picture=signature_picture(), place='1,10,10,60,20')
    with pytest.raises(ValueError, match='is signed'):
        tools.sign(first, out, picture=signature_picture(), place='1,10,10,60,20')
    tools.sign(first, out, key, 'blue7', picture=signature_picture(), place='2,10,10,60,20')
    assert [found[2] for found in signatures(out)] == [True, True]


@pytest.mark.parametrize(
    'picture,place,error',
    [
        (b'', '', 'draw your signature'),
        (b'GIF89a', '1,1,1,9,9', 'can not read the picture'),
        (signature_picture(), '', 'where'),
        (signature_picture(), '1,1,1,9,9;2,1,1,9,9', 'one place'),
        (signature_picture(), '5,1,1,9,9', 'no page'),
    ],
)
def test_bad_picture(tmpdir, letter, picture, place, error):
    with pytest.raises(ValueError, match=error):
        tools.sign(letter, str(tmpdir.join('out.pdf')), picture=picture, place=place)
