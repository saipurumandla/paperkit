import json

import pytest

from eval.answers import HERE, has_answer, judge, make_pdf
from paperkit.ask.question import NOTHING, Answer
from paperkit.ask.text import read_pages


@pytest.mark.parametrize(
    'text,expected,right',
    [
        ('The rent is 940 euro.', ['940'], True),
        ('The rent is 1940 euro.', ['940'], False),
        ('From 17 March on', ['March 17', '17 march'], True),
        ('Three parts', ['three', '3'], True),
        ('', ['3'], False),
    ],
)
def test_has_answer(text, expected, right):
    assert has_answer(text, expected) == right


def test_judge():
    rent = {'answer': ['940'], 'pages': [1]}
    nothing = {'answer': None, 'pages': []}
    assert judge(rent, Answer('940 euro', [1, 2], True)) == 'right'
    assert judge(rent, Answer('940 euro', [2], True)) == 'wrong page'
    assert judge(rent, Answer('900 euro', [1], True)) == 'wrong'
    assert judge(rent, NOTHING) == 'not found'
    assert judge(nothing, NOTHING) == 'right'
    assert judge(nothing, Answer('940 euro', [1], True)) == 'made up'


def test_every_question_has_its_document(tmpdir):
    with open(f'{HERE}/questions.json', encoding='utf-8') as f:
        questions = json.load(f)
    for name in {question['file'] for question in questions}:
        pages = {page.number for page in read_pages(make_pdf(name, str(tmpdir)))}
        for question in questions:
            if question['file'] == name:
                assert set(question['pages']) <= pages
                assert bool(question['pages']) == (question['answer'] is not None)
