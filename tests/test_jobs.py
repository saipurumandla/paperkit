import json
from io import BytesIO

from PIL import Image
from rq import Queue, SimpleWorker

from helpers import make_pdf
from paperkit import jobs, settings, tools


def work():
    queue = Queue('paperkit', connection=jobs.connection)
    SimpleWorker([queue], connection=jobs.connection).work(burst=True)


def post(client, url, path, **fields):
    with open(path, 'rb') as f:
        fields['files'] = (BytesIO(f.read()), 'bills.pdf')
    return client.post(url, data=fields)


def get_json(client, url):
    return json.loads(client.get(url).data.decode())


def test_job_gives_the_file(client, queue, tmpdir):
    Image.new('RGB', (30, 40), 'red').save(str(tmpdir.join('a.jpg')))
    pdf = str(tmpdir.join('a.pdf'))
    tools.images_to_pdf([str(tmpdir.join('a.jpg'))], pdf)
    r = post(client, '/extract-images', pdf)
    assert r.status_code == 303
    page = client.get(r.headers['Location'])
    assert b'Waiting' in page.data
    assert client.get(r.headers['Location'] + '/file').status_code == 404
    work()
    page = client.get(r.headers['Location'])
    assert b'Download images.zip' in page.data
    done = client.get(r.headers['Location'] + '/file')
    assert 'images.zip' in done.headers['Content-Disposition']


def test_job_shows_the_error(client, queue, tmpdir):
    r = post(client, '/extract-images', make_pdf(tmpdir.join('a.pdf'), [101]))
    work()
    page = client.get(r.headers['Location'])
    assert b'no images in bills.pdf' in page.data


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
    assert seen == [{'state': 'running', 'progress': '2/5'}]
    job = jobs.find(job_id)
    assert (job['state'], job['error']) == ('failed', jobs.BROKEN)
    page = client.get('/job/' + job_id)
    assert b'went wrong' in page.data
    assert b'oops' not in page.data


def test_job_is_forgotten(queue, tmpdir):
    job_id = jobs.start('compress', {}, str(tmpdir), {})
    left = jobs.connection.ttl(jobs.key(job_id))
    assert 0 < left <= (settings.KEEP_HOURS + 1) * 60 * 60


def test_unknown_job(client, queue):
    for url in ['/job/nothing', '/job/nothing/state', '/job/nothing/file']:
        assert client.get(url).status_code == 404


def test_redis_is_down(client, monkeypatch, tmpdir):
    down = jobs.StrictRedis(port=1)
    monkeypatch.setattr(jobs, 'connection', down)
    r = post(client, '/compress', make_pdf(tmpdir.join('a.pdf'), [101]))
    assert r.status_code == 503
    assert b'try later' in r.data
