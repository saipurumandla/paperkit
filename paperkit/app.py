import logging

from fastapi import FastAPI
from fastapi.middleware.wsgi import WSGIMiddleware
from fastapi.responses import HTMLResponse

from paperkit import cleaner, web
from paperkit.middleware import LimitBody, TooBig
from paperkit.routers.api import api

log = logging.getLogger('paperkit')
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(LimitBody)
app.add_event_handler('startup', cleaner.start)
app.mount('/api', api)
# todo: move the pages too, flask holds the whole upload in memory here
app.mount('/', WSGIMiddleware(web.app))


@app.exception_handler(TooBig)
def too_big(request, error):
    with web.app.test_request_context('/too-big'):
        return HTMLResponse(*web.too_big())
