import os
import subprocess
import sys
import tempfile
import time

import fake_model
import httpx
import pytest
from helpers import free_port


@pytest.fixture(scope='session')
def fake():
    server = fake_model.start(['qwen2.5:7b'])
    yield server
    server.shutdown()


@pytest.fixture(scope='session')
def site(redis_server, fake):
    port = free_port()
    redis_port = redis_server.connection_pool.connection_kwargs['port']
    address = f'http://127.0.0.1:{port}'
    with tempfile.TemporaryDirectory() as folder:
        env = os.environ | {
            'PAPERKIT_FOLDER': folder,
            'PAPERKIT_REDIS_URL': f'redis://127.0.0.1:{redis_port}/0',
            'PAPERKIT_OLLAMA_URL': f'http://127.0.0.1:{fake.server_port}',
            'PAPERKIT_PER_MINUTE': '0',
        }
        web = [sys.executable, '-m', 'uvicorn', 'paperkit.app:app', '--port', str(port)]
        worker = [sys.executable, '-m', 'paperkit.worker']
        programs = [subprocess.Popen(command, env=env) for command in (web, worker)]
        for _ in range(100):
            try:
                httpx.get(address)
                break
            except httpx.ConnectError:
                time.sleep(0.1)
        yield address
        for program in programs:
            program.terminate()
            program.wait()


@pytest.fixture(scope='session')
def base_url(site):
    return site


@pytest.fixture(autouse=True)
def no_errors(page):
    """Every test fails when the page has an error in its scripts."""
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    yield
    assert errors == []
