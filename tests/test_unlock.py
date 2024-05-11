import shutil
import subprocess
import sys

import pytest
from helpers import make_pdf, widths
from pypdf import PdfReader, PdfWriter

from paperkit import tools


@pytest.fixture
def plain(tmpdir):
    return make_pdf(tmpdir.join('plain.pdf'), [101, 102])


def lock(plain, path, user, owner):
    writer = PdfWriter()
    writer.append_pages_from_reader(PdfReader(plain))
    writer.encrypt(user, owner)
    with open(path, 'wb') as f:
        writer.write(f)


@pytest.mark.parametrize(
    'user,owner,password',
    [
        ('blue7', 'red9', 'blue7'),
        ('blue7', 'red9', 'red9'),
        ('', 'red9', ''),
    ],
)
def test_unlock(tmpdir, plain, user, owner, password):
    locked, out = str(tmpdir.join('locked.pdf')), str(tmpdir.join('out.pdf'))
    lock(plain, locked, user, owner)
    tools.unlock(locked, out, password)
    assert not PdfReader(out).is_encrypted
    assert widths(out) == [101, 102]


@pytest.mark.parametrize(
    'password,message',
    [
        ('blue8', 'password is wrong'),
        ('', 'opens only with its password'),
    ],
)
def test_wrong_password(tmpdir, plain, password, message):
    locked, out = str(tmpdir.join('locked.pdf')), tmpdir.join('out.pdf')
    lock(plain, locked, 'blue7', 'red9')
    with pytest.raises(ValueError) as e:
        tools.unlock(locked, str(out), password)
    assert message in str(e.value)
    assert not out.check()


@pytest.mark.skipif(not shutil.which('qpdf'), reason='qpdf is not installed')
def test_aes(tmpdir, plain):
    locked, out = str(tmpdir.join('locked.pdf')), str(tmpdir.join('out.pdf'))
    subprocess.check_call(['qpdf', '--encrypt', 'grün', 'red9', '256', '--', plain, locked])
    tools.unlock(locked, out, 'grün')
    assert widths(out) == [101, 102]


def test_file_without_password(tmpdir, plain):
    with pytest.raises(ValueError) as e:
        tools.unlock(plain, str(tmpdir.join('out.pdf')), 'x')
    assert 'has no password' in str(e.value)


def test_damaged(tmpdir, plain):
    with open(plain, 'rb') as f:
        tmpdir.join('half.pdf').write_binary(f.read(400))
    with pytest.raises(ValueError) as e:
        tools.unlock(str(tmpdir.join('half.pdf')), str(tmpdir.join('out.pdf')))
    assert 'damaged' in str(e.value)


def test_unlock_in_a_thread(tmpdir, plain):
    # the web app answers in threads
    locked, out = str(tmpdir.join('locked.pdf')), str(tmpdir.join('out.pdf'))
    lock(plain, locked, 'blue7', 'red9')
    code = (
        'import sys, threading\n'
        'from paperkit import tools\n'
        'thread = threading.Thread(target=tools.unlock, args=sys.argv[1:])\n'
        'thread.start()\n'
    )
    subprocess.check_call([sys.executable, '-c', code, locked, out, 'blue7'], timeout=20)
    assert widths(out) == [101, 102]
