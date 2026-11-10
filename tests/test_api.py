import os
import re
import signal
import zipfile
from io import BytesIO

import pytest
from helpers import make_pdf, widths
from pypdf import PdfReader
from test_images import make_image
from test_jobs import work

from paperkit import jobs, settings
from paperkit.catalog import TOOLS
from paperkit.options import Compress
from paperkit.quick import QUICK_TOOLS


@pytest.fixture
def three(tmpdir):
    with open(make_pdf(tmpdir.join('three.pdf'), [101, 102, 103]), 'rb') as f:
        return f.read()


def post(client, tool, files, **options):
    files = [('files', (name, data)) for name, data in files]
    return client.post(f'/api/tools/{tool}', data=options, files=files)


def answer(response):
    assert response.headers['Content-Type'] == 'application/json'
    return response.json()


def test_list_of_tools(client):
    tools = {tool['name']: tool for tool in answer(client.get('/api/tools'))['tools']}
    assert len(tools) == len(TOOLS)
    assert tools['page-numbers']['options']['first'] == '1'
    assert tools['page-numbers']['options_schema']['properties']['first']['minimum'] == 0
    assert tools['merge']['many_files'] and not tools['merge']['slow']
    assert tools['ocr']['slow']
    assert tools['web-page']['files'] is None


def test_every_tool_has_code():
    assert set(TOOLS) == set(QUICK_TOOLS) | set(jobs.SLOW_TOOLS)
    assert not set(QUICK_TOOLS) & set(jobs.SLOW_TOOLS)


@pytest.mark.parametrize(
    'tool,options,expected',
    [
        ('rotate', {'angle': '90', 'pages': '2'}, [101, 102, 103]),
        ('remove', {'pages': '2'}, [101, 103]),
        ('reorder', {'order': '3,1,2'}, [103, 101, 102]),
        ('crop', {'top': '10'}, [101, 102, 103]),
        ('watermark', {'text': 'Draft'}, [101, 102, 103]),
        ('page-numbers', {}, [101, 102, 103]),
        ('hidden-data', {}, [101, 102, 103]),
    ],
)
def test_quick_tools(client, three, tool, options, expected):
    r = post(client, tool, [('a.pdf', three)], **options)
    assert r.status_code == 200
    assert 'attachment' in r.headers['Content-Disposition']
    assert widths(BytesIO(r.content)) == expected


def test_merge(client, three):
    r = post(client, 'merge', [('2.pdf', three), ('1.pdf', three)])
    assert widths(BytesIO(r.content)) == [101, 102, 103] * 2


@pytest.mark.parametrize('tool', ['split', 'bates'])
def test_zip(client, three, tool):
    r = post(client, tool, [('a.pdf', three)])
    names = zipfile.ZipFile(BytesIO(r.content)).namelist()
    assert names == (['a.pdf'] if tool == 'bates' else ['a-1.pdf', 'a-2.pdf', 'a-3.pdf'])


def test_images_to_pdf(client, tmpdir):
    with open(make_image(tmpdir.join('a.png'), (100, 50)), 'rb') as f:
        r = post(client, 'images-to-pdf', [('a.png', f.read())])
    assert len(PdfReader(BytesIO(r.content)).pages) == 1


def test_password_and_unlock(client, three):
    locked = post(client, 'password', [('a.pdf', three)], password='blue7').content
    assert PdfReader(BytesIO(locked)).is_encrypted
    r = post(client, 'unlock', [('a.pdf', locked)], password='red')
    assert (r.status_code, 'password' in answer(r)['error']) == (400, True)
    r = post(client, 'unlock', [('a.pdf', locked)], password='blue7')
    assert widths(BytesIO(r.content)) == [101, 102, 103]


@pytest.mark.parametrize(
    'tool,names,options,message',
    [
        ('rotate', ['a.pdf'], {'angle': '45'}, 'angle must be 90, 180 or 270'),
        ('rotate', ['a.pdf'], {'angel': '90'}, 'angel is not an option of this tool'),
        ('rotate', ['a.pdf', 'b.pdf'], {}, 'choose only one file'),
        ('rotate', [], {}, 'choose a file first'),
        ('merge', ['a.pdf'], {}, 'choose at least 2 files'),
        ('ocr', [], {}, 'choose a file first'),
        ('images-to-pdf', ['a.pdf'], {}, 'a.pdf is not a jpg or png image'),
    ],
)
def test_wrong_request(client, three, tool, names, options, message):
    r = post(client, tool, [(name, three) for name in names], **options)
    assert r.status_code == 400
    assert answer(r) == {'error': message}


def test_error_has_no_path(client):
    r = post(client, 'rotate', [('bill.pdf', b'%PDF-1.4 cut')])
    assert r.status_code == 400
    assert answer(r)['error'].startswith('can not read bill.pdf')


@pytest.mark.parametrize(
    'method,url,status',
    [
        ('GET', '/api/tools/rotate', 405),
        ('POST', '/api/tools/nothing', 404),
        ('GET', '/api/nothing', 404),
        ('GET', '/api/jobs/nothing', 404),
        ('GET', '/api/jobs/nothing/file', 404),
        ('DELETE', '/api/jobs/nothing', 404),
    ],
)
def test_errors_are_json(client, queue, method, url, status):
    r = client.request(method, url)
    assert r.status_code == status
    assert list(answer(r)) == ['error']


def test_too_big(client, three, monkeypatch):
    monkeypatch.setattr(settings, 'MAX_MB', 0)
    r = post(client, 'rotate', [('a.pdf', three)])
    assert r.status_code == 413
    assert 'MB' in answer(r)['error']


def broken(files, folder, options):
    return 1 / 0


def killed(files, folder, options):
    os.kill(os.getpid(), signal.SIGKILL)


def endless(files, folder, options):
    while True:
        pass


@pytest.mark.parametrize('tool', [broken, killed])
def test_broken_tool(client, three, monkeypatch, tool):
    monkeypatch.setitem(QUICK_TOOLS, 'rotate', tool)
    r = post(client, 'rotate', [('a.pdf', three)])
    assert r.status_code == 500
    assert answer(r) == {'error': jobs.BROKEN}


def test_endless_tool_is_stopped(client, three, monkeypatch):
    monkeypatch.setitem(QUICK_TOOLS, 'rotate', endless)
    monkeypatch.setattr(settings, 'QUICK_SECONDS', 1)
    r = post(client, 'rotate', [('a.pdf', three)])
    assert (r.status_code, 'too long' in answer(r)['error']) == (400, True)


def test_too_big_without_length(client, three, monkeypatch):
    monkeypatch.setattr(settings, 'MAX_MB', 0.001)
    start = b'--x\r\nContent-Disposition: form-data; name="a"\r\n\r\n'
    r = client.post(
        '/api/tools/rotate',
        content=(part for part in [start] + [b'x' * 900] * 5),
        headers={'Content-Type': 'multipart/form-data; boundary=x'},
    )
    assert r.status_code == 413


@pytest.mark.parametrize(
    'kind,body',
    [
        ('multipart/form-data', b'x'),
        ('multipart/form-data; boundary=x', b'hello'),
        (
            'multipart/form-data; boundary=x',
            b'--x\r\nContent-Disposition: form-data\r\n\r\na\r\n--x--\r\n',
        ),
    ],
)
def test_broken_upload(client, kind, body):
    r = client.post('/api/tools/rotate', content=body, headers={'Content-Type': kind})
    assert r.status_code == 400
    assert answer(r)['error']


def test_slow_tool(client, queue, three, monkeypatch):
    def fake(files, folder, options, progress):
        assert options == Compress(level='normal')
        progress(3, 3)
        return list(files)[0]

    monkeypatch.setitem(jobs.SLOW_TOOLS, 'compress', fake)
    r = post(client, 'compress', [('a.pdf', three)])
    assert r.status_code == 202
    job = answer(r)
    assert (job['state'], 'file' in job) == ('queued', False)
    assert re.search(f'/api/jobs/{job["id"]}$', r.headers['Location'])
    assert client.get(f'/api/jobs/{job["id"]}/file').status_code == 404
    work()
    done = answer(client.get(r.headers['Location']))
    assert (done['state'], done['progress']) == ('done', '3/3')
    assert client.get(done['file']).content == three


def test_failed_job(client, queue):
    r = client.post('/api/tools/web-page', data={'url': 'ftp://example.com'})
    work()
    job = answer(client.get(r.headers['Location']))
    assert job['state'] == 'failed'
    assert job['error']


def test_cancel(client, queue, three):
    url = post(client, 'compress', [('a.pdf', three)]).headers['Location']
    assert answer(client.delete(url))['state'] == 'canceled'
    assert answer(client.get(url))['state'] == 'canceled'


def test_redis_is_down(client, three, monkeypatch):
    monkeypatch.setattr(jobs, 'connection', jobs.Redis(port=1))
    r = post(client, 'compress', [('a.pdf', three)])
    assert r.status_code == 503
    assert 'switched off' in answer(r)['error']
