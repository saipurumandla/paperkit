import logging
import os

from fastapi import FastAPI
from fastapi.middleware.wsgi import WSGIMiddleware
from fastapi.staticfiles import StaticFiles
from redis.exceptions import ConnectionError as RedisDown
from starlette.exceptions import HTTPException

from paperkit import cleaner, settings, web
from paperkit.middleware import LimitBody, LimitRequests, TooBig
from paperkit.pages import problem
from paperkit.routers import pages
from paperkit.routers.api import api, error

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
# todo: move the job pages too
app.mount('/', WSGIMiddleware(web.app))


@app.exception_handler(TooBig)
def too_big(request, e):
    return problem('Files are too big', f'All files together can have {settings.MAX_MB} MB.', 413)


@app.exception_handler(RedisDown)
def redis_down(request, e):
    log.error('cant reach redis: %s', e)
    return problem('This did not work', 'Slow tools are switched off now, try later.', 503)


@app.exception_handler(HTTPException)
def http_error(request, e):
    return problem('This did not work', str(e.detail), e.status_code)
