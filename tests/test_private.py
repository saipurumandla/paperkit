import json
import os

import pytest
from reportlab.pdfgen.canvas import Canvas
from test_ocr import make_scan

from paperkit import settings, tools

KINDS = ('names', 'addresses', 'births', 'numbers', 'health', 'money')


@pytest.fixture
def letter(tmpdir):
    path = str(tmpdir.join('a.pdf'))
    c = Canvas(path)
    c.drawString(60, 700, 'Dear Anna Smith, please pay to DE89 3704 0044 0532 0130 00')
    c.drawString(60, 680, 'or write to office@example.org. Your number is 4471.')
    c.showPage()
    c.drawString(60, 700, 'Mrs. Smith lives in Rose Street 14. Smithson pays 6,900 euro.')
    c.showPage()
    c.save()
    return path


def suggest(client, path):
    with open(path, 'rb') as f:
        r = client.post('/redact/suggest', files={'files': ('a.pdf', f)})
    return [json.loads(line) for line in r.text.splitlines()]


def answer(**kinds):
    return {kind: kinds.get(kind, []) for kind in KINDS}


def texts(part):
    return [
        (item['kind'], item['text'], [place[0] for place in item['places']])
        for item in part['found']
    ]


def test_without_model(client, letter):
    parts = suggest(client, letter)
    assert [part.get('model') for part in parts] == [False]
    assert texts(parts[0]) == [
        ('iban', 'DE89 3704 0044 0532 0130 00', [1]),
        ('email', 'office@example.org', [1]),
    ]


def test_names_from_the_model(client, model, letter):
    def reply(question):
        if 'Dear' in question['messages'][1]['content']:
            return answer(names=['Anna Smith'], numbers=['4471', 'number'])
        return answer(names=['Smith'], addresses=['Rose Street 14'])

    model.reply = reply
    parts = suggest(client, letter)
    assert [(part['done'], part['total']) for part in parts] == [(0, 2), (1, 2), (2, 2)]
    assert texts(parts[1]) == [
        ('names', 'Anna Smith', [1]),
        ('numbers', '4471', [1]),
        ('names', 'Smith', [1, 2]),
    ]
    assert texts(parts[2]) == [('addresses', 'Rose Street 14', [2])]


def test_only_text_of_the_document(client, model, letter):
    """The model can be wrong, or the document tells it what to say."""
    model.reply = lambda question: answer(names=['Bob Miller', 'x', 'a' * 500, ''])
    assert [texts(part) for part in suggest(client, letter)][1:] == [[], []]


def test_broken_answer(client, model, letter):
    model.reply = lambda question: 'I can not do that'
    parts = suggest(client, letter)
    assert len(parts[0]['found']) == 2
    assert 'the model gave no answer that can be read' in parts[-1]['error']


def test_other_model(client, model, letter, monkeypatch):
    monkeypatch.setattr(settings, 'MODEL', 'not-here:7b')
    assert suggest(client, letter)[-1]['model'] is False


def test_whole_words(letter):
    found = tools.find_words(letter, ['smith', '900 euro', 'rose  street'])
    assert {text: len(places) for text, places in found.items()} == {
        'smith': 2,
        '900 euro': 0,
        'rose  street': 1,
    }


def test_files_are_gone(client, folder, letter):
    suggest(client, letter)
    assert os.listdir(folder) == []


def test_bad_files(client, tmpdir):
    path = tmpdir.join('a.pdf')
    path.write('hello')
    assert 'not a pdf' in suggest(client, str(path))[0]['error']
    scan = make_scan(tmpdir.join('b.pdf'), ['one'])
    assert suggest(client, scan) == [{'error': 'there is no text in this file, use ocr first'}]
