import shutil
import socket
import subprocess
import time

import pytest
import redis

from paperkit import jobs, settings, web


@pytest.fixture
def client(tmpdir, monkeypatch):
    monkeypatch.setattr(settings, 'FOLDER', str(tmpdir.mkdir('uploads')))
    web.app.config['TESTING'] = True
    return web.app.test_client()


@pytest.fixture(scope='session')
def redis_server():
    if not shutil.which('redis-server'):
        pytest.skip('redis-server is not installed')
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    server = subprocess.Popen(['redis-server', '--port', str(port), '--save', '',
                               '--bind', '127.0.0.1'], stdout=subprocess.DEVNULL)
    connection = redis.StrictRedis(port=port)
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
