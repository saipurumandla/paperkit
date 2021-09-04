from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from paperkit import settings
from paperkit.limits import client_address, seconds_to_wait


class TooBig(Exception):
    pass


class LimitRequests:
    """Not a BaseHTTPMiddleware, that one keeps the whole download in memory."""

    def __init__(self, app, answer):
        self.app = app
        self.answer = answer

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http' and scope['method'] == 'POST':
            seconds = await run_in_threadpool(seconds_to_wait, client_address(scope))
            if seconds:
                await self.answer(scope, seconds)(scope, receive, send)
                return
        await self.app(scope, receive, send)


class LimitBody:
    """Stops an upload as soon as it is too big, also when no length was sent."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        most = settings.MAX_MB * 1024 * 1024
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return
        length = dict(scope['headers']).get(b'content-length', b'')
        read = 0

        async def limited():
            nonlocal read
            message = await receive()
            read += len(message.get('body', b''))
            if read > most or length.isdigit() and int(length) > most:
                raise TooBig()
            return message
        await self.app(scope, limited, send)
