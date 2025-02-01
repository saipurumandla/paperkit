from typing import TypeVar

import httpx
from ollama import Client, ResponseError
from pydantic import BaseModel, ValidationError

from paperkit import settings

Answer = TypeVar('Answer', bound=BaseModel)

CHECK_SECONDS = 3


class NoModel(ValueError):
    """Nobody can answer now. The text says what to do about it."""


def offline() -> NoModel:
    return NoModel(
        'this tool needs Ollama with a local model, and it is not running at '
        f'{settings.OLLAMA_URL}. All other tools work without it'
    )


def missing() -> NoModel:
    return NoModel(
        f'Ollama is running but has no model {settings.MODEL}, '
        f'get it with: ollama pull {settings.MODEL}'
    )


def check_model() -> None:
    """Raises NoModel when a question can not be answered now."""
    try:
        models = Client(settings.OLLAMA_URL, timeout=CHECK_SECONDS).list().models
    except (ConnectionError, httpx.HTTPError, ResponseError):
        raise offline()
    # without a tag ollama means latest
    names = {model.model.removesuffix(':latest') for model in models}
    if settings.MODEL.removesuffix(':latest') not in names:
        raise missing()


def ask_model(rules: str, text: str, answer: type[Answer]) -> Answer:
    """Sends one question to the local model and reads the answer into a pydantic class."""
    client = Client(settings.OLLAMA_URL, timeout=settings.MODEL_SECONDS)
    try:
        reply = client.chat(
            settings.MODEL,
            messages=[{'role': 'system', 'content': rules}, {'role': 'user', 'content': text}],
            format=answer.model_json_schema(),
            # ollama cuts longer text without a word, so the size is set here
            options={'num_ctx': settings.CONTEXT, 'temperature': 0, 'seed': 1},
        )
        return answer.model_validate_json(reply.message.content)
    except ValidationError:
        raise ValueError('the model gave no answer that can be read, try it again')
    except httpx.TimeoutException:
        raise ValueError('the model takes too long, try less pages')
    except ResponseError as e:
        raise missing() if e.status_code == 404 else offline()
    except (ConnectionError, httpx.HTTPError):
        raise offline()
