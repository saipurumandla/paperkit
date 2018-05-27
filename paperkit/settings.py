import os
import tempfile


def number(name, default):
    value = os.environ.get(name, default)
    try:
        value = int(value)
    except ValueError:
        raise SystemExit('{} must be a number, not "{}"'.format(name, value))
    if value < 1:
        raise SystemExit('{} must be 1 or more'.format(name))
    return value


MAX_MB = number('PAPERKIT_MAX_MB', 100)
KEEP_HOURS = number('PAPERKIT_KEEP_HOURS', 1)
PROGRAM_SECONDS = number('PAPERKIT_PROGRAM_SECONDS', 600)
OFFICE_SECONDS = number('PAPERKIT_OFFICE_SECONDS', 120)
JOB_SECONDS = number('PAPERKIT_JOB_SECONDS', 900)
FOLDER = os.environ.get('PAPERKIT_FOLDER') or tempfile.gettempdir()
REDIS_URL = os.environ.get('PAPERKIT_REDIS_URL') or 'redis://localhost:6379/0'
