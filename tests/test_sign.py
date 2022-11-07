import datetime
import os

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from pyhanko.pdf_utils.reader import PdfFileReader
from pyhanko.sign.validation import validate_pdf_signature

from helpers import make_pdf
from paperkit import tools


def make_key(name='Anna Smith', password=b'blue7'):
    key = rsa.generate_private_key(65537, 2048)
    who = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, name)])
    now = datetime.datetime.utcnow()
    usage = x509.KeyUsage(True, True, False, False, False, False, False, False, False)
    certificate = (x509.CertificateBuilder().subject_name(who).issuer_name(who)
                   .public_key(key.public_key()).serial_number(x509.random_serial_number())
                   .not_valid_before(now - datetime.timedelta(days=1))
                   .not_valid_after(now + datetime.timedelta(days=30))
                   .add_extension(usage, critical=True).sign(key, hashes.SHA256()))
    lock = (serialization.BestAvailableEncryption(password) if password
            else serialization.NoEncryption())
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
            found.append((status.signing_cert.subject.native['common_name'],
                          signature.sig_object.get('/Reason'), status.intact and status.valid))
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


@pytest.mark.parametrize('data,password,error', [
    (None, 'red', 'wrong password'), (None, '', 'wrong password'), (b'hello', '', 'not a .p12'),
    (b'', '', 'choose your key'),
])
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
        r = client.post('/api/tools/sign', files=[('files', ('a.pdf', f)), ('key', b'x' * 200000)])
    assert (r.status_code, r.json()) == (400, {'error': 'the key file is too big'})


def test_other_files_in_api(client, letter):
    with open(letter, 'rb') as f:
        r = client.post('/api/tools/rotate', files=[('files', ('a.pdf', f)), ('key', b'x')])
    assert r.status_code == 400
