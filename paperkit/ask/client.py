from collections.abc import Iterator
from contextlib import contextmanager

import httpx
from ollama import Client, ResponseError
from pydantic import BaseModel, ValidationError

from paperkit import settings

CHECK_SECONDS = 3
# glm-ocr knows these words, other models understand them too
READ = 'Text Recognition:'


class NoModel(ValueError):
    """Nobody can answer now. The text says what to do about it."""


def offline() -> NoModel:
    return NoModel(
        'this tool needs Ollama with a local model, and it is not running at '
        f'{settings.OLLAMA_URL}. All other tools work without it'
    )


def missing(model: str) -> NoModel:
    return NoModel(f'Ollama is running but has no model {model}, get it with: ollama pull {model}')


def check_model(wanted: str | None = None) -> None:
    """Raises NoModel when a question can not be answered now."""
    wanted = wanted or settings.MODEL
    try:
        models = Client(settings.OLLAMA_URL, timeout=CHECK_SECONDS).list().models
    except (ConnectionError, httpx.HTTPError, ResponseError):
        raise offline()
    # without a tag ollama means latest
    names = {model.model.removesuffix(':latest') for model in models}
    if wanted.removesuffix(':latest') not in names:
        raise missing(wanted)


@contextmanager
def clear_errors(model: str) -> Iterator[None]:
    try:
        yield
    except ValidationError:
        raise ValueError('the model gave no answer that can be read, try it again')
    except httpx.TimeoutException:
        raise ValueError('the model takes too long, try less pages')
    except ResponseError as e:
        if e.status_code == 404:
            raise missing(model)
        raise ValueError(f'Ollama could not run {model}, the reason is in its log')
    except (ConnectionError, httpx.HTTPError):
        raise offline()


def ask_model[Answer: BaseModel](rules: str, text: str, answer: type[Answer]) -> Answer:
    """Sends one question to the local model and reads the answer into a pydantic class."""
    client = Client(settings.OLLAMA_URL, timeout=settings.MODEL_SECONDS)
    with clear_errors(settings.MODEL):
        reply = client.chat(
            settings.MODEL,
            messages=[{'role': 'system', 'content': rules}, {'role': 'user', 'content': text}],
            format=answer.model_json_schema(),
            # newer models write long thoughts first, they need no help for this
            think=False,
            # ollama cuts longer text without a word, so the size is set here
            options={'num_ctx': settings.CONTEXT, 'temperature': 0, 'seed': 1},
        )
        return answer.model_validate_json(reply.message.content)


def read_picture(picture: bytes) -> str:
    """The text in a picture, written by the vision model."""
    client = Client(settings.OLLAMA_URL, timeout=settings.MODEL_SECONDS)
    with clear_errors(settings.VISION_MODEL):
        reply = client.chat(
            settings.VISION_MODEL,
            messages=[{'role': 'user', 'content': READ, 'images': [picture]}],
            think=False,
            # on a bad page it can write the same line for ever
            options={
                'num_ctx': 2 * settings.CONTEXT,
                'num_predict': settings.CONTEXT,
                'temperature': 0,
                'seed': 1,
            },
        )
    if reply.done_reason == 'length':
        raise ValueError('a page has too much text for the model, take tesseract for this file')
    return reply.message.content or ''
