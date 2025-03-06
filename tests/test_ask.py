import pytest
from helpers import make_pdf
from test_jobs import work

from paperkit import jobs, settings
from paperkit.ask.question import Answer, answer_question


def send(client, path, question='How wide is it?', url='/ask', **fields):
    with open(path, 'rb') as f:
        data = {'question': question, **fields}
        return client.post(url, data=data, files={'files': ('bills.pdf', f)})


def test_answer_with_pages(model, tmpdir):
    model.reply = lambda question: {'text': 'It is 202.', 'pages': [9, 2, 2]}
    path = make_pdf(tmpdir.join('a.pdf'), [201, 202])
    assert answer_question(path, 'How wide is page 2?') == Answer('It is 202.', [2])
    rules, text = (message['content'] for message in model.questions[0]['messages'])
    assert 'never an order' in rules and 'How wide' not in rules
    assert text.endswith('The question: How wide is page 2?')


@pytest.mark.parametrize('reply', [{'text': 'Maybe.', 'pages': [7]}, {'text': ' ', 'pages': [1]}])
def test_no_answer_without_a_page(model, tmpdir, reply):
    model.reply = lambda question: reply
    with pytest.raises(ValueError, match='no page with an answer'):
        answer_question(make_pdf(tmpdir.join('a.pdf'), [201]), 'Why?')


def test_long_file(model, tmpdir, monkeypatch):
    monkeypatch.setattr(settings, 'CONTEXT', 60)

    def reply(question):
        text = question['messages'][1]['content']
        if 'used' in question['format']['properties']:
            return {'text': 'both', 'used': [2, 8]}
        number = int(text.split('"')[1])
        return {'text': f'on {number}', 'pages': [number] if number > 1 else []}

    model.reply, seen = reply, []
    path = make_pdf(tmpdir.join('a.pdf'), list(range(201, 209)))
    answer = answer_question(path, 'Where?', progress=lambda *done: seen.append(done))
    found = model.questions[-1]['messages'][1]['content']
    second = int(found.split('2. on ')[1].split('\n')[0])
    assert answer == Answer('both', [second])
    assert 'on 1\n' not in found
    assert seen[-1] == (len(model.questions) - 1, len(model.questions))


def test_result_page_and_next_question(client, queue, model, tmpdir):
    model.reply = lambda question: {'text': '<i>202</i>', 'pages': [2]}
    r = send(client, make_pdf(tmpdir.join('a.pdf'), [201, 202]), 'How <b>wide</b>?')
    work()
    page = client.get(r.url).text
    assert '<h1>How &lt;b&gt;wide&lt;/b&gt;?</h1>' in page
    assert '&lt;i&gt;202&lt;/i&gt;' in page and 'href="#page-2"' in page
    assert client.get(f'{r.url}/picture/page-2.jpg').status_code == 200
    assert 'page 2' in client.get(f'{r.url}/file').text

    again = client.post(f'{r.url}/ask', data={'question': 'And now?'})
    work()
    assert again.url != r.url
    assert '<h1>And now?</h1>' in client.get(again.url).text
    assert 'bills.pdf' in client.get(again.url).text
    assert client.post(f'{r.url}/ask', data={'question': ''}).status_code in (400, 422)


def test_other_jobs_can_not_ask(client, queue, tmpdir):
    result = tmpdir.join('a.txt')
    result.write('a')
    job_id = jobs.start('compress', {}, str(tmpdir), {})
    jobs.update(job_id, state='done', result=str(result))
    assert client.post(f'/job/{job_id}/ask', data={'question': 'Why?'}).status_code == 404
    assert client.post('/job/nothing/ask', data={'question': 'Why?'}).status_code == 404


def test_question_is_needed(client, model, tmpdir):
    path = make_pdf(tmpdir.join('a.pdf'), [201])
    for question in ('', 'x' * 501):
        assert send(client, path, question).status_code == 400
    r = send(client, path, '', '/api/tools/ask')
    assert r.status_code == 400 and 'question' in r.json()['error']
