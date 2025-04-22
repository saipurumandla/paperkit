"""Asks the real model all questions of questions.json and counts the right answers.

python -m eval.answers
"""

import json
import os
import re
import tempfile
import time

import fitz

from paperkit import settings
from paperkit.ask.client import check_model
from paperkit.ask.question import Answer, answer_question

HERE = os.path.dirname(__file__)


def make_pdf(name: str, folder: str) -> str:
    with open(os.path.join(HERE, 'documents', f'{name}.txt'), encoding='utf-8') as f:
        pages = f.read().split('\n---\n')
    path = os.path.join(folder, f'{name}.pdf')
    with fitz.open() as doc:
        for text in pages:
            sheet = doc.new_page()
            if sheet.insert_textbox((50, 50, 560, 800), text, fontsize=10, fontname='helv') < 0:
                raise ValueError(f'a page of {name} has too much text')
        doc.save(path)
    return path


def has_answer(text: str, expected: list[str]) -> bool:
    text = text.casefold().replace('\xa0', ' ')
    return any(re.search(r'(?<!\w)' + re.escape(words.casefold()), text) for words in expected)


def judge(question: dict, answer: Answer) -> str:
    if question['answer'] is None:
        return 'made up' if answer.found else 'right'
    if not answer.found:
        return 'not found'
    if not has_answer(answer.text, question['answer']):
        return 'wrong'
    return 'right' if set(answer.pages) & set(question['pages']) else 'wrong page'


def main() -> None:
    check_model()
    with open(os.path.join(HERE, 'questions.json'), encoding='utf-8') as f:
        questions = json.load(f)
    results = {True: [], False: []}
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as folder:
        for question in questions:
            path = make_pdf(question['file'], folder)
            answer = answer_question(path, question['question'])
            result = judge(question, answer)
            results[question['answer'] is not None].append(result)
            if result != 'right':
                print(f'{result}: {question["file"]}, {question["question"]}')
                print(f'    {answer.text} {answer.pages}')
    seconds = (time.monotonic() - start) / len(questions)
    print(f'{settings.MODEL}, context {settings.CONTEXT}, {seconds:.1f} seconds for a question')
    for with_answer, name in ((True, 'answer in the document'), (False, 'no answer in it')):
        found = results[with_answer]
        counts = ', '.join(f'{found.count(one)} {one}' for one in sorted(set(found)))
        print(f'{name}: {len(found)} questions, {counts}')


if __name__ == '__main__':
    main()
