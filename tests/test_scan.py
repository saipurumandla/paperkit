import fitz
import pikepdf
import pytest
from helpers import make_pdf
from test_jobs import work
from test_ocr import make_scan

from eval.scans import count_found, count_wrong, split_words
from paperkit import settings
from paperkit.ask.client import NoModel
from paperkit.ask.scan import clean, read_scan


@pytest.fixture
def reader(model, monkeypatch):
    model.models.append(settings.VISION_MODEL + ':latest')
    model.reply = lambda question: '# Dear **Anna**\n\n\nZoë owes 900 €, Привет 你好'
    return model


def test_text_is_behind_the_page(reader, tmpdir):
    out, seen = str(tmpdir.join('out.pdf')), []
    path = make_scan(tmpdir.join('a.pdf'), ['one', 'two'])
    with fitz.open(path) as doc:
        before = [page.get_pixmap().samples for page in doc]
    read_scan(path, out, lambda *done: seen.append(done))
    with fitz.open(out) as doc:
        assert [page.get_pixmap().samples for page in doc] == before
        text = doc[0].get_text()
        assert 'Dear Anna' in text and 'Zoë owes 900 €, Привет 你好' in text
        assert doc[1].search_for('900')
    assert seen == [(0, 2), (1, 2)]
    question = reader.questions[0]
    assert question['model'] == 'glm-ocr' and question['messages'][0]['images'][0]


@pytest.mark.parametrize('turn', [90, 180, 270])
def test_turned_page(reader, tmpdir, turn):
    path, out = make_scan(tmpdir.join('a.pdf'), ['one']), str(tmpdir.join('out.pdf'))
    with pikepdf.open(path, allow_overwriting_input=True) as pdf:
        pdf.pages[0].Rotate = turn
        pdf.save(path)
    read_scan(path, out)
    with fitz.open(out) as doc:
        place = doc[0].search_for('Anna')[0] * doc[0].rotation_matrix
        assert doc[0].rotation == turn and doc[0].rect.contains(place)


def test_pages_with_text_stay(reader, tmpdir):
    path = make_pdf(tmpdir.join('a.pdf'), [201])
    with pytest.raises(ValueError, match='no scanned page without text'):
        read_scan(path, str(tmpdir.join('out.pdf')))
    assert not reader.questions


def test_answer_that_is_cut(reader, tmpdir):
    reader.reason = 'length'
    out = tmpdir.join('out.pdf')
    with pytest.raises(ValueError, match='too much text for the model'):
        read_scan(make_scan(tmpdir.join('a.pdf'), ['one']), str(out))
    assert not out.exists()


def test_empty_answer(reader, tmpdir):
    reader.reply = lambda question: ''
    out = str(tmpdir.join('out.pdf'))
    read_scan(make_scan(tmpdir.join('a.pdf'), ['one']), out)
    with fitz.open(out) as doc:
        assert doc[0].get_text().strip() == ''


def test_clean():
    assert clean('## Title\n\n**900** euro\n```text\nx\n```') == 'Title\n900 euro\nx'


def test_without_vision_model(model, client, tmpdir):
    with pytest.raises(NoModel, match='ollama pull glm-ocr'):
        read_scan(make_scan(tmpdir.join('a.pdf'), ['one']), str(tmpdir.join('out.pdf')))
    page = client.get('/ocr').text
    assert 'value="model" disabled' in page and 'ollama pull glm-ocr' in page
    assert 'class="main" disabled' not in page


def test_route(client, queue, reader, tmpdir):
    assert 'value="model" disabled' not in client.get('/ocr').text
    with open(make_scan(tmpdir.join('a.pdf'), ['one']), 'rb') as f:
        r = client.post('/ocr', data={'reader': 'model'}, files={'files': ('a.pdf', f)})
    work()
    with fitz.open(stream=client.get(f'{r.url}/file').content) as doc:
        assert 'Dear Anna' in doc[0].get_text()


def test_count_of_the_comparison():
    right = split_words('The re-\nport of 1.\nEuroſt')
    assert right == ['the', 'report', 'of', '1', 'eurost']
    assert count_wrong(right, right) == 0
    assert count_wrong(right, ['the', 'port', 'of', 'x', '1']) == 3
    assert count_found(right, ['1', 'of', 'of', 'the']) == 3
