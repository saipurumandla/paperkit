import shutil
import socket
import subprocess
import tempfile
import time

import fake_model
import pytest
import redis
from fastapi.testclient import TestClient

from paperkit import jobs, settings
from paperkit.app import app


@pytest.fixture
def folder(monkeypatch):
    # ocrmypdf makes a socket there, so the path must be short
    with tempfile.TemporaryDirectory() as folder:
        monkeypatch.setattr(settings, 'FOLDER', folder)
        yield folder


@pytest.fixture
def client(folder):
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture(scope='session')
def redis_server():
    if not shutil.which('redis-server'):
        pytest.skip('redis-server is not installed')
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    server = subprocess.Popen(
        ['redis-server', '--port', str(port), '--save', '', '--bind', '127.0.0.1'],
        stdout=subprocess.DEVNULL,
    )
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


@pytest.fixture(autouse=True)
def no_real_redis(monkeypatch):
    # a redis on this computer would count all tests as one visitor
    monkeypatch.setattr(jobs, 'connection', redis.Redis(port=9))


@pytest.fixture(autouse=True)
def no_real_model(monkeypatch):
    # a real ollama on this computer must not take part in the tests
    monkeypatch.setattr(settings, 'OLLAMA_URL', 'http://127.0.0.1:9')


@pytest.fixture
def model(no_real_model, monkeypatch):
    server = fake_model.start([settings.MODEL])
    monkeypatch.setattr(settings, 'OLLAMA_URL', f'http://127.0.0.1:{server.server_port}')
    yield server
    server.shutdown()
    server.server_close()
