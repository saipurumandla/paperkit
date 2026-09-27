import os
import tempfile


def number(name, default, least=1):
    value = os.environ.get(name, default)
    try:
        value = int(value)
    except ValueError:
        raise SystemExit(f'{name} must be a number, not "{value}"')
    if value < least:
        raise SystemExit(f'{name} must be {least} or more')
    return value


MAX_MB = number('PAPERKIT_MAX_MB', 100)
KEEP_HOURS = number('PAPERKIT_KEEP_HOURS', 1)
QUICK_SECONDS = number('PAPERKIT_QUICK_SECONDS', 120)
PROGRAM_SECONDS = number('PAPERKIT_PROGRAM_SECONDS', 600)
OFFICE_SECONDS = number('PAPERKIT_OFFICE_SECONDS', 120)
JOB_SECONDS = number('PAPERKIT_JOB_SECONDS', 900)
PER_MINUTE = number('PAPERKIT_PER_MINUTE', 60, least=0)
PROXIES = number('PAPERKIT_PROXIES', 0, least=0)
FOLDER = os.environ.get('PAPERKIT_FOLDER') or tempfile.gettempdir()
MODEL_SECONDS = number('PAPERKIT_MODEL_SECONDS', 300)
CONTEXT = number('PAPERKIT_CONTEXT', 8192, least=2048)
REDIS_URL = os.environ.get('PAPERKIT_REDIS_URL') or 'redis://localhost:6379/0'
OLLAMA_URL = os.environ.get('PAPERKIT_OLLAMA_URL') or 'http://localhost:11434'
MODEL = os.environ.get('PAPERKIT_MODEL') or 'qwen2.5:7b'
VISION_MODEL = os.environ.get('PAPERKIT_VISION_MODEL') or 'glm-ocr'
MCP_FOLDER = os.path.expanduser(os.environ.get('PAPERKIT_MCP_FOLDER') or '')
MCP_ASK = os.environ.get('PAPERKIT_MCP_ASK') != 'no'
