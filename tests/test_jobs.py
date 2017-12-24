from io import BytesIO

from PIL import Image
from rq import Queue, SimpleWorker

from helpers import make_pdf
from paperkit import jobs, tools


def work():
    queue = Queue('paperkit', connection=jobs.connection)
    SimpleWorker([queue], connection=jobs.connection).work(burst=True)


def post(client, url, path, **fields):
    with open(path, 'rb') as f:
        fields['files'] = (BytesIO(f.read()), 'bills.pdf')
    return client.post(url, data=fields)


def test_job_gives_the_file(client, queue, tmpdir):
    Image.new('RGB', (30, 40), 'red').save(str(tmpdir.join('a.jpg')))
    pdf = str(tmpdir.join('a.pdf'))
    tools.images_to_pdf([str(tmpdir.join('a.jpg'))], pdf)
    r = post(client, '/extract-images', pdf)
    assert r.status_code == 303
    page = client.get(r.headers['Location'])
    assert b'Working' in page.data
    work()
    done = client.get(r.headers['Location'])
    assert 'images.zip' in done.headers['Content-Disposition']


def test_job_shows_the_error(client, queue, tmpdir):
    r = post(client, '/extract-images', make_pdf(tmpdir.join('a.pdf'), [101]))
    work()
    page = client.get(r.headers['Location'])
    assert b'no images in bills.pdf' in page.data


def test_unknown_job(client, queue):
    assert client.get('/job/nothing').status_code == 404


def test_redis_is_down(client, monkeypatch, tmpdir):
    down = jobs.StrictRedis(port=1)
    monkeypatch.setattr(jobs, 'connection', down)
    r = post(client, '/compress', make_pdf(tmpdir.join('a.pdf'), [101]))
    assert r.status_code == 503
    assert b'try later' in r.data
