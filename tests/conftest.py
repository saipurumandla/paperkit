import shutil
import socket
import subprocess
import tempfile
import time

import pytest
import redis
from fastapi.testclient import TestClient

from paperkit import jobs, settings, web
from paperkit.app import app


@pytest.fixture
def folder(monkeypatch):
    # ocrmypdf makes a socket there, so the path must be short
    with tempfile.TemporaryDirectory() as folder:
        monkeypatch.setattr(settings, 'FOLDER', folder)
        yield folder


@pytest.fixture
def client(folder):
    web.app.config['TESTING'] = True
    return web.app.test_client()


@pytest.fixture
def new_client(folder):
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope='session')
def redis_server():
    if not shutil.which('redis-server'):
        pytest.skip('redis-server is not installed')
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    server = subprocess.Popen(['redis-server', '--port', str(port), '--save', '',
                               '--bind', '127.0.0.1'], stdout=subprocess.DEVNULL)
    connection = redis.Redis(port=port)
    for _ in range(50):
        try:
            connection.ping()
            break
        except redis.ConnectionError:
            time.sleep(0.1)
    yield connection
    server.kill()
    server.wait()


@pytest.fixture
def queue(redis_server, monkeypatch):
    redis_server.flushall()
    monkeypatch.setattr(jobs, 'connection', redis_server)
