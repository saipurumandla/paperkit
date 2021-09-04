from uvicorn.workers import UvicornWorker


class Worker(UvicornWorker):
    # limits.py looks at the proxy header itself
    CONFIG_KWARGS = {**UvicornWorker.CONFIG_KWARGS, 'proxy_headers': False}
