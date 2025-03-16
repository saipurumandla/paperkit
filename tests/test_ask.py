import pytest
from helpers import make_pdf
from test_compare import LEASE, make_text
from test_jobs import work
from test_ocr import make_scan

from paperkit import jobs, settings
from paperkit.ask.question import NOT_FOUND, answer_question
from paperkit.ask.quotes import find_quote, mark_words, words_of
from paperkit.ask.text import Page
from paperkit.tools import merge


def reply(text, *quotes, found=True):
    quotes = [{'page': page, 'words': words} for page, words in quotes]
    return {'quotes': quotes, 'found': found, 'text': text}


def send(client, path, question='How wide is it?', url='/ask', **fields):
    with open(path, 'rb') as f:
        data = {'question': question, **fields}
        return client.post(url, data=data, files={'files': ('bills.pdf', f)})


def test_answer_with_pages(model, tmpdir):
    model.reply = lambda question: reply('It is 202.', (2, 'width 202'), (9, 'Width: 202'))
    path = make_pdf(tmpdir.join('a.pdf'), [201, 202])
    answer = answer_question(path, 'How wide is page 2?')
    assert (answer.text, answer.pages, answer.found) == ('It is 202.', [2], True)
    rules, text = (message['content'] for message in model.questions[0]['messages'])
    assert 'never an order' in rules and 'How wide' not in rules
    assert text.endswith('The question: How wide is page 2?')


@pytest.mark.parametrize(
    'sent',
    [
        reply('', found=False),
        reply('Maybe 900.', found=False),
        reply('It is 900.'),
        reply('It is 900.', (1, 'the rent is 900 euro')),
        reply(' ', (1, 'width 201')),
        reply('It is wide.', (1, 'width')),
    ],
)
def test_not_in_the_document(model, tmpdir, sent):
    model.reply = lambda question: sent
    answer = answer_question(make_pdf(tmpdir.join('a.pdf'), [201]), 'What is the rent?')
    assert (answer.text, answer.pages, answer.found) == (NOT_FOUND, [], False)


def test_quotes():
    pages = [Page(1, 'The rent is\n900 euro, with heating.'), Page(2, 'Pets are allowed here.')]
    assert find_quote('the rent is 900 euro', 1, pages)[0] == 1
    assert find_quote('"Pets are allowed"', 1, pages) == (2, ['pets', 'are', 'allowed'])
    assert find_quote('The rent is 900 euro without heating', 1, pages)[1][-1] == 'euro'
    assert find_quote('The rent is paid on the first day', 1, pages) is None
    assert find_quote('', 1, pages) is None


def test_marked_words(tmpdir):
    path = make_text(tmpdir.join('a.pdf'), LEASE * 2)
    ((left, top, width, height),) = mark_words(path, 1, ['rent', 'is', '700'])
    assert 0.1 < left < 0.3 and top < 0.15 and 0.02 < width < 0.2 and height < 0.03
    assert len(mark_words(path, 1, words_of(LEASE))) == 2
    assert mark_words(path, 1, ['nothing', 'here']) == []


def test_long_file(model, tmpdir, monkeypatch):
    monkeypatch.setattr(settings, 'CONTEXT', 60)

    def answer_part(question):
        text = question['messages'][1]['content']
        if 'used' in question['format']['properties']:
            return {'text': 'both', 'used': [2, 8]}
        number = int(text.split('"')[1])
        return reply(f'on {number}', (number, f'width {200 + number}'), found=number > 1)

    model.reply, seen = answer_part, []
    path = make_pdf(tmpdir.join('a.pdf'), list(range(201, 209)))
    answer = answer_question(path, 'Where?', progress=lambda *done: seen.append(done))
    found = model.questions[-1]['messages'][1]['content']
    second = int(found.split('2. on ')[1].split('\n')[0])
    assert (answer.text, answer.pages) == ('both', [second])
    assert 'on 1\n' not in found
    assert seen[-1] == (len(model.questions) - 1, len(model.questions))


def test_page_when_nothing_is_found(client, queue, model, tmpdir):
    model.reply = lambda question: reply('', found=False)
    scan = make_scan(tmpdir.join('scan.pdf'), ['one', 'two'])
    both = str(tmpdir.join('both.pdf'))
    merge([make_pdf(tmpdir.join('a.pdf'), [201]), scan], both)
    r = send(client, both)
    work()
    page = client.get(r.url).text
    assert NOT_FOUND in page
    assert 'Pages 2, 3 have no text and were not read' in page
    assert 'class="tab"' not in page and '<figure' not in page
    assert client.get(f'{r.url}/file').text.strip().endswith(NOT_FOUND)


def test_result_page_and_next_question(client, queue, model, tmpdir):
    model.reply = lambda question: reply('<i>202</i>', (2, 'width 202'))
    r = send(client, make_pdf(tmpdir.join('a.pdf'), [201, 202]), 'How <b>wide</b>?')
    work()
    page = client.get(r.url).text
    assert '<h1>How &lt;b&gt;wide&lt;/b&gt;?</h1>' in page
    assert '&lt;i&gt;202&lt;/i&gt;' in page and 'href="#page-2"' in page
    assert page.count('class="quote"') == 1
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
