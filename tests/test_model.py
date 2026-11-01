import time

import pytest
from pydantic import BaseModel

from paperkit import settings
from paperkit.ask.client import NoModel, ask_model, check_model


class City(BaseModel):
    name: str


def test_question(model):
    model.reply = lambda question: {'name': 'Bremen'}
    assert ask_model('Find the city.', 'I live in Bremen', City) == City(name='Bremen')
    (question,) = model.questions
    assert question['model'] == settings.MODEL
    assert [message['role'] for message in question['messages']] == ['system', 'user']
    assert question['format']['required'] == ['name']
    # the text would be cut without a word
    assert question['options']['num_ctx'] == settings.CONTEXT
    assert question['think'] is False


def test_ollama_is_off(client):
    with pytest.raises(NoModel, match='is not running at http://127.0.0.1:9'):
        check_model()
    with pytest.raises(NoModel, match='All other tools work without it'):
        ask_model('', '', City)
    r = client.get('/api/model')
    assert (r.status_code, r.json()['ready']) == (200, False)
    assert 'not running' in r.json()['problem']


def test_model_is_not_downloaded(model, client):
    model.models = ['mistral:latest']
    with pytest.raises(NoModel, match='get it with: ollama pull qwen'):
        check_model()
    with pytest.raises(NoModel, match='ollama pull'):
        ask_model('', '', City)


def test_model_is_there(model, client, monkeypatch):
    assert client.get('/api/model').json() == {'model': settings.MODEL, 'ready': True}
    model.models = ['mistral:latest']
    monkeypatch.setattr(settings, 'MODEL', 'mistral')
    check_model()


@pytest.mark.parametrize('answer', ['', 'Bremen', '{"name": ', '{"city": "Bremen"}'])
def test_answer_that_can_not_be_read(model, answer):
    model.reply = lambda question: answer
    with pytest.raises(ValueError, match='no answer that can be read'):
        ask_model('', '', City)


def test_model_that_crashes(model):
    model.broken = True
    with pytest.raises(ValueError, match='could not run qwen2.5:7b, the reason is in its log'):
        ask_model('', 'Where?', City)


def test_too_slow(model, monkeypatch):
    monkeypatch.setattr(settings, 'MODEL_SECONDS', 0.01)
    model.reply = lambda question: time.sleep(0.5) or {}
    with pytest.raises(ValueError, match='takes too long'):
        ask_model('', '', City)
