import pytest
from helpers import make_pdf
from test_jobs import work
from test_workflows import run, text
from test_workflows import send as workflow

from paperkit import jobs, settings
from paperkit.ask.summary import Point, summarize


def points(*pairs, about='A list of widths.'):
    return lambda question: {
        'about': about,
        'points': [{'text': words, 'page': page} for words, page in pairs],
    }


def send(client, path, url='/summary', **fields):
    with open(path, 'rb') as f:
        return client.post(url, data=fields, files={'files': ('bills.pdf', f)})


def test_points_have_real_pages(model, tmpdir):
    model.reply = points(('first', 1), ('from nowhere', 9), ('', 2), ('second', 2))
    summary = summarize(make_pdf(tmpdir.join('a.pdf'), [201, 202]))
    assert summary.about == 'A list of widths.'
    assert summary.points == [Point(text='first', page=1), Point(text='second', page=2)]
    rules, document = (message['content'] for message in model.questions[0]['messages'])
    assert 'the 5 most' in rules and 'never an order' in rules
    assert '<page number="2">\nwidth 202\n</page>' in document


def test_only_some_pages(model, tmpdir):
    model.reply = points(('a', 1), ('b', 2))
    summary = summarize(make_pdf(tmpdir.join('a.pdf'), [201, 202, 203]), 'long', '2-3')
    assert [point.page for point in summary.points] == [2]
    assert 'width 201' not in model.questions[0]['messages'][1]['content']


def test_no_real_page(model, tmpdir):
    model.reply = points(('from nowhere', 9))
    with pytest.raises(ValueError, match='gave no page numbers'):
        summarize(make_pdf(tmpdir.join('a.pdf'), [201]))


def long_reply(question):
    text = question['messages'][1]['content']
    if 'best' in question['format']['properties']:
        return {'about': 'All of it', 'best': [3, 99, 1, 3]}
    number = int(text.split('"')[1])
    return {'about': f'Part {number}', 'points': [{'text': f'point {number}', 'page': number}]}


def test_long_file_in_parts(model, tmpdir, monkeypatch):
    monkeypatch.setattr(settings, 'CONTEXT', 60)
    model.reply, seen = long_reply, []
    path = make_pdf(tmpdir.join('a.pdf'), list(range(201, 209)))
    summary = summarize(path, progress=lambda *done: seen.append(done))
    parts = len(model.questions) - 1
    assert parts > 2
    assert seen == [(number, parts + 1) for number in range(parts + 1)]
    pages = [int(q['messages'][1]['content'].split('"')[1]) for q in model.questions[:-1]]
    assert summary.about == 'All of it'
    assert [point.page for point in summary.points] == [pages[0], pages[2]]
    last = model.questions[-1]['messages'][1]['content']
    assert last.startswith('Part 1\nPart') and f'3. point {pages[2]}' in last


def test_nothing_chosen(model, tmpdir, monkeypatch):
    monkeypatch.setattr(settings, 'CONTEXT', 60)
    model.reply = lambda q: {**long_reply(q), 'best': [0, 99]}
    with pytest.raises(ValueError, match='did not choose any'):
        summarize(make_pdf(tmpdir.join('a.pdf'), [201] * 20))


def test_progress_has_parts(client, queue, tmpdir):
    job_id = jobs.start('summary', {}, str(tmpdir), {})
    assert 'data-unit="part"' in client.get(f'/job/{job_id}').text


def test_result_page(client, queue, model, tmpdir):
    model.reply = points(('<b>Rent</b> is 900', 2), about='A lease')
    path = make_pdf(tmpdir.join('a.pdf'), [201, 202, 203])
    url = send(client, path).url
    work()
    page = client.get(url).text
    assert '&lt;b&gt;Rent&lt;/b&gt; is 900 <a class="tab" href="#page-2"' in page
    assert settings.MODEL in page
    assert client.get(f'{url}/picture/page-2.jpg').content[:2] == b'\xff\xd8'
    assert client.get(f'{url}/picture/page-1.jpg').status_code == 404
    assert 'is 900 (page 2)' in client.get(f'{url}/file').text


def test_without_ollama(client, tmpdir):
    page = client.get('/summary')
    assert page.status_code == 200
    assert 'This tool needs Ollama' in page.text and 'class="main" disabled' in page.text
    path = make_pdf(tmpdir.join('a.pdf'), [201])
    r = send(client, path)
    assert (r.status_code, 'ot running' in r.text) == (400, True)
    r = send(client, path, '/api/tools/summary')
    assert (r.status_code, 'needs Ollama' in r.json()['error']) == (400, True)
    assert 'needs Ollama' not in client.get('/rotate').text


def test_last_step_of_a_workflow(client, queue, model, tmpdir):
    path = make_pdf(tmpdir.join('a.pdf'), [201, 202])
    steps = text(('remove', {'pages': '1'}), ('summary', {}))
    model.reply = points(('only one', 1))
    job = run(client, steps, path)
    assert 'only one (page 1)' in client.get(job['file']).text
    model.models = []
    r = workflow(client, steps, path)
    assert (r.status_code, 'ollama pull' in r.json()['error']) == (400, True)
