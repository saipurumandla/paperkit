import logging
import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from redis.exceptions import ConnectionError as RedisDown
from starlette.exceptions import HTTPException

from paperkit import cleaner, settings
from paperkit.answers import OPEN
from paperkit.log import setup
from paperkit.middleware import LimitBody, LimitRequests, TooBig
from paperkit.pages import problem
from paperkit.routers import jobs, pages, workflows
from paperkit.routers.api import api, error

setup()
log = logging.getLogger('paperkit')


def too_fast(scope, seconds):
    headers = {'Retry-After': str(seconds)}
    if scope['path'].startswith('/api/'):
        return error(429, f'too many requests, wait {seconds} seconds', headers)
    return problem('Too many files at once', f'Wait {seconds} seconds and send it again.',
                   429, headers)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(LimitBody)
app.add_middleware(LimitRequests, answer=too_fast)
app.add_event_handler('startup', cleaner.start)
app.mount('/api', api)
app.mount('/static', StaticFiles(directory=os.path.join(os.path.dirname(__file__), 'static')))
app.include_router(pages.router)
app.include_router(jobs.router)
app.include_router(workflows.router)


@app.exception_handler(TooBig)
def too_big(request, e):
    return too_big_page()


# nginx sends visitors here too
@app.api_route('/too-big', methods=OPEN)
def too_big_page():
    return problem('Files are too big', f'All files together can have {settings.MAX_MB} MB.', 413)


@app.exception_handler(RedisDown)
def redis_down(request, e):
    log.error('cant reach redis: %s', e)
    return problem('This did not work', 'Slow tools are switched off now, try later.', 503)


@app.exception_handler(HTTPException)
def http_error(request, e):
    if e.status_code == 404:
        return problem('Nothing here', 'Maybe the file is already deleted. You can make it again.',
                       404)
    return problem('This did not work', str(e.detail), e.status_code)


@app.exception_handler(Exception)
def broken(request, e):
    return problem('This did not work', 'Something went wrong on the server.', 500)
