import logging
import os
import time

from PIL import Image
from rq import Queue, SimpleWorker

from helpers import make_pdf
from paperkit import jobs, settings, tools
from paperkit.tools import common


def work():
    queue = Queue('paperkit', connection=jobs.connection)
    SimpleWorker([queue], connection=jobs.connection).work(burst=True)


def post(client, url, path, **fields):
    with open(path, 'rb') as f:
        files = {'files': ('bills.pdf', f)}
        return client.post(url, data=fields, files=files, follow_redirects=False)


def get_json(client, url):
    return client.get(url).json()


def test_job_gives_the_file(client, queue, tmpdir):
    Image.new('RGB', (30, 40), 'red').save(str(tmpdir.join('a.jpg')))
    pdf = str(tmpdir.join('a.pdf'))
    tools.images_to_pdf([str(tmpdir.join('a.jpg'))], pdf)
    r = post(client, '/extract-images', pdf)
    assert r.status_code == 303
    page = client.get(r.headers['Location'])
    assert b'Waiting' in page.content
    assert client.get(r.headers['Location'] + '/file').status_code == 404
    work()
    page = client.get(r.headers['Location'])
    assert b'Download images.zip' in page.content
    done = client.get(r.headers['Location'] + '/file')
    assert 'images.zip' in done.headers['Content-Disposition']


def test_job_shows_the_error(client, queue, tmpdir):
    r = post(client, '/extract-images', make_pdf(tmpdir.join('a.pdf'), [101]))
    work()
    page = client.get(r.headers['Location'])
    assert b'no images in bills.pdf' in page.content


def test_states(client, queue, tmpdir, monkeypatch):
    seen = []

    def fake(files, folder, options, progress):
        progress(2, 5)
        seen.append(get_json(client, f'/job/{job_id}/state'))
        raise KeyError('oops')
    monkeypatch.setitem(jobs.SLOW_TOOLS, 'compress', fake)
    job_id = jobs.start('compress', {}, str(tmpdir), {})
    assert jobs.find(job_id)['state'] == 'queued'
    work()
    assert seen == [{'state': 'running', 'progress': '2/5', 'steps': []}]
    job = jobs.find(job_id)
    assert (job['state'], job['error']) == ('failed', jobs.BROKEN)
    page = client.get('/job/' + job_id)
    assert b'went wrong' in page.content
    assert b'oops' not in page.content


def test_cancel_waiting_job(client, queue, tmpdir):
    r = post(client, '/compress', make_pdf(tmpdir.join('a.pdf'), [101]), level='normal')
    url = r.headers['Location']
    assert len(os.listdir(settings.FOLDER)) == 1
    client.post(url + '/cancel')
    assert b'Canceled' in client.get(url).content
    assert os.listdir(settings.FOLDER) == []
    work()
    assert get_json(client, url + '/state')['state'] == 'canceled'


def test_cancel_running_job(client, queue, tmpdir, monkeypatch):
    def slow(files, folder, options, progress):
        client.post(f'/job/{job_id}/cancel')
        common.run_program(['sleep', '20'], 'a.pdf')
    monkeypatch.setitem(jobs.SLOW_TOOLS, 'compress', slow)
    folder = tmpdir.mkdir('job')
    job_id = jobs.start('compress', {}, str(folder), {})
    start = time.time()
    work()
    assert time.time() - start < 10
    assert get_json(client, f'/job/{job_id}/state')['state'] == 'canceled'
    assert not folder.check()


def test_cancel_finished_job(client, queue, tmpdir, monkeypatch):
    monkeypatch.setitem(jobs.SLOW_TOOLS, 'compress', lambda *args: 'a.pdf')
    job_id = jobs.start('compress', {}, str(tmpdir), {})
    work()
    client.post(f'/job/{job_id}/cancel')
    client.post('/job/nothing/cancel')
    assert get_json(client, f'/job/{job_id}/state')['state'] == 'done'


def test_job_is_forgotten(queue, tmpdir):
    job_id = jobs.start('compress', {}, str(tmpdir), {})
    left = jobs.connection.ttl(jobs.key(job_id))
    assert 0 < left <= (settings.KEEP_HOURS + 1) * 60 * 60


def test_unknown_job(client, queue):
    for url in ['/job/nothing', '/job/nothing/state', '/job/nothing/file']:
        assert client.get(url).status_code == 404


def test_redis_is_down(client, monkeypatch, tmpdir):
    down = jobs.Redis(port=1)
    monkeypatch.setattr(jobs, 'connection', down)
    r = post(client, '/compress', make_pdf(tmpdir.join('a.pdf'), [101]))
    assert r.status_code == 503
    assert b'try later' in r.content


def test_log_has_job_id_but_no_names(client, queue, tmpdir):
    lines = []
    handler = logging.Handler()
    handler.emit = lambda record: lines.append(record.getMessage())
    logging.getLogger().addHandler(handler)
    try:
        r = post(client, '/extract-images', make_pdf(tmpdir.join('a.pdf'), [101]))
        page = client.post('/web-page', data={'url': 'http://127.0.0.1:1/secret'},
                           follow_redirects=False)
        work()
    finally:
        logging.getLogger().removeHandler(handler)
    for response in (r, page):
        job_id = response.headers['Location'].split('/')[-1]
        steps = [line.split()[2].rstrip(',') for line in lines
                 if line.startswith(f'job {job_id}')]
        assert steps == ['queued', 'started', 'refused']
    assert 'bills' not in ''.join(lines)
    assert 'secret' not in ''.join(lines)
