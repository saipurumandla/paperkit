import os
import shutil
import signal
import subprocess
import sys
import time

import pytest
from rq import Queue, Worker

from paperkit import jobs, settings
from test_blank import make_pages
from test_ocr import make_scan
from test_straighten import make_crooked
from test_office import make_odt


@pytest.fixture
def worker(client, queue):
    """The same process as on the server."""
    port = jobs.connection.connection_pool.connection_kwargs['port']
    env = dict(os.environ, PAPERKIT_REDIS_URL=f'redis://127.0.0.1:{port}/0',
               PAPERKIT_FOLDER=settings.FOLDER)
    process = subprocess.Popen([sys.executable, '-m', 'paperkit.worker'], env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    yield process
    process.terminate()
    process.wait()


def work():
    # this one starts a child for every job, SimpleWorker does not
    queue = Queue('paperkit', connection=jobs.connection)
    Worker([queue], connection=jobs.connection).work(burst=True)


def wait_for(job_id, states, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        job = jobs.find(job_id)
        if job['state'] in states:
            return job
        time.sleep(0.1)
    raise AssertionError(f'job is still {job["state"]}')


def send(client, url, path, **fields):
    with open(path, 'rb') as f:
        r = client.post(url, data=fields, files={'files': ('bills', f)}, follow_redirects=False)
    assert r.status_code == 303
    return r.headers['Location'].split('/')[-1]


@pytest.mark.parametrize('url,program,fields,start', [
    ('/compress', 'gs', {'level': 'strong'}, b'%PDF-'),
    ('/extract-images', 'pdfimages', {}, b'PK'),
    ('/repair', 'python3', {}, b'%PDF-'),
    ('/pdf-to-jpg', 'pdftoppm', {'dpi': '75', 'pages': ''}, b'PK'),
    ('/pdf-to-jpg', 'pdftoppm', {'dpi': '75', 'pages': '2'}, b'\xff\xd8'),
    ('/ocr', 'tesseract', {'language': 'eng'}, b'%PDF-'),
    ('/straighten', 'pdftoppm', {}, b'%PDF-'),
    ('/blank', 'pdftoppm', {}, b'%PDF-'),
    ('/office', 'soffice', {}, b'%PDF-'),
])
def test_every_slow_tool(client, worker, tmpdir, url, program, fields, start):
    if not shutil.which(program):
        pytest.skip(f'{program} is not installed')
    if url == '/office':
        path = make_odt(tmpdir.join('a.odt'))
    elif url == '/straighten':
        path = make_crooked(tmpdir.join('a.pdf'), [3])
    elif url == '/blank':
        path = make_pages(tmpdir.join('a.pdf'), ['one', ''])
    else:
        path = make_scan(tmpdir.join('a.pdf'), ['first', 'second'])
    job_id = send(client, url, path, **fields)
    job = wait_for(job_id, ['done', 'failed'])
    assert job['error'] == ''
    assert client.get(f'/job/{job_id}/file').content.startswith(start)


def test_web_page_job_refuses_local_address(client, worker):
    r = client.post('/web-page', data={'url': 'http://127.0.0.1:1/'},
                    follow_redirects=False)
    job = wait_for(r.headers['Location'].split('/')[-1], ['done', 'failed'])
    assert job['state'] == 'failed'
    assert job['error'] != jobs.BROKEN


def test_wrong_option(client, worker, tmpdir):
    path = make_scan(tmpdir.join('a.pdf'), ['first'])
    job = wait_for(send(client, '/pdf-to-jpg', path, dpi='x', pages=''), ['done', 'failed'])
    assert 'dpi must be' in job['error']


def test_job_takes_too_long(queue, tmpdir, monkeypatch):
    monkeypatch.setattr(settings, 'JOB_SECONDS', 1)
    monkeypatch.setitem(jobs.SLOW_TOOLS, 'compress', lambda *args: time.sleep(20))
    job_id = jobs.start('compress', {}, str(tmpdir), {})
    work()
    job = jobs.find(job_id)
    assert job['state'] == 'failed'
    assert 'takes too long' in job['error']


def test_killed_child_and_next_job(queue, tmpdir, monkeypatch):
    def killed(*args):
        os.kill(os.getpid(), signal.SIGKILL)
    monkeypatch.setitem(jobs.SLOW_TOOLS, 'compress', killed)
    monkeypatch.setitem(jobs.SLOW_TOOLS, 'ocr', lambda *args: 'a.pdf')
    first = jobs.start('compress', {}, str(tmpdir), {})
    second = jobs.start('ocr', {}, str(tmpdir), {})
    work()
    job = jobs.find(first)
    assert (job['state'], job['error']) == ('failed', jobs.BROKEN)
    assert jobs.find(second)['state'] == 'done'


def test_jobs_run_in_order(queue, tmpdir, monkeypatch):
    log = tmpdir.join('log')
    monkeypatch.setitem(jobs.SLOW_TOOLS, 'compress',
                        lambda files, folder, options, progress:
                        log.write(options['name'], mode='a') or 'a.pdf')
    for name in 'abc':
        jobs.start('compress', {}, str(tmpdir), {'name': name})
    work()
    assert log.read() == 'abc'
