import json
import logging
import os
import shutil
import signal
import threading
import time
import uuid
from contextlib import contextmanager

from redis import Redis
from rq import Queue
from rq.exceptions import NoSuchJobError
from rq.job import Job
from rq.timeouts import JobTimeoutException

from paperkit import settings
from paperkit.files import user_message
from paperkit.slow import SLOW_TOOLS
from paperkit.workflows.run import run_on_many, run_workflow

# these count parts of the text and not pages
PARTS = ('summary', 'ask', 'translate')
BROKEN = 'something went wrong on the server'

log = logging.getLogger('paperkit')
connection = Redis.from_url(settings.REDIS_URL)


def key(job_id):
    return f'paperkit:job:{job_id}'


def update(job_id, **fields):
    connection.hset(key(job_id), mapping=fields)
    connection.expire(key(job_id), (settings.KEEP_HOURS + 1) * 60 * 60)


def find(job_id):
    saved = connection.hgetall(key(job_id))
    if not saved:
        return None
    job = {name.decode(): value.decode() for name, value in saved.items()}
    unit = 'file' if job['tool'] == 'invoices' else 'part' if job['tool'] in PARTS else 'step'
    job.setdefault('unit', unit)
    job['steps'] = json.loads(job.get('steps', '[]'))
    if 'canceled' in job:
        job['state'] = 'canceled'
    elif job['state'] in ('queued', 'running') and is_lost(job_id):
        job.update(state='failed', error=BROKEN)
    return job


def is_lost(job_id):
    # a killed worker process cant write its own state
    try:
        return Job.fetch(job_id, connection=connection).is_failed
    except NoSuchJobError:
        return False


class Canceled(BaseException):
    """Not an Exception, so no tool can catch it by mistake."""


def raise_canceled(signum, frame):
    raise Canceled()


def is_canceled(job_id):
    # own field, so the worker cant overwrite it with a new state
    return connection.hexists(key(job_id), 'canceled')


@contextmanager
def stop_when_canceled(job_id):
    finished = threading.Event()

    def watch():
        while not finished.wait(0.5):
            if is_canceled(job_id):
                os.kill(os.getpid(), signal.SIGUSR1)
                return

    signal.signal(signal.SIGUSR1, raise_canceled)
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    try:
        yield
    finally:
        finished.set()
        watcher.join()
        signal.signal(signal.SIGUSR1, signal.SIG_IGN)


def run(job_id, tool, files, folder, options):
    try:
        with stop_when_canceled(job_id):
            run_tool(job_id, tool, files, folder, options)
    except Canceled:
        log.info('job %s stopped, user canceled it', job_id)
        shutil.rmtree(folder, ignore_errors=True)


def run_tool(job_id, tool, files, folder, options):
    def progress(done, total):
        update(job_id, progress=f'{done}/{total}')

    def show_steps(steps):
        done = sum(step['state'] in ('done', 'failed') for step in steps)
        update(job_id, progress=f'{done}/{len(steps)}', steps=json.dumps(steps))

    if is_canceled(job_id):
        raise Canceled()
    update(job_id, state='running')
    log.info('job %s started, %s', job_id, tool)
    start = time.monotonic()
    try:
        if tool == 'workflow':
            run_all = run_on_many if is_batch(files, options) else run_workflow
            result = run_all(files, folder, options, show_steps)
        else:
            result = SLOW_TOOLS[tool](files, folder, options, progress)
    except ValueError as e:
        # e has only the random file name, but for a web page it has the address
        log.info('job %s refused, %s', job_id, e if files else 'no details for web pages')
        update(job_id, state='failed', error=user_message(e, files))
    except JobTimeoutException:
        log.warning('job %s stopped after %s seconds', job_id, settings.JOB_SECONDS)
        update(job_id, state='failed', error='this takes too long, try a smaller file')
        raise
    except Exception as e:
        log.error('job %s broke, %s', job_id, type(e).__name__)
        update(job_id, state='failed', error=BROKEN)
        raise
    else:
        if is_canceled(job_id):
            raise Canceled()
        update(job_id, state='done', result=result)
        log.info('job %s done in %.1f seconds', job_id, time.monotonic() - start)


def cancel(job_id):
    job = find(job_id)
    if job is None or job['state'] not in ('queued', 'running'):
        return
    update(job_id, canceled='yes')
    log.info('job %s canceled while %s', job_id, job['state'])
    if job['state'] == 'queued':
        shutil.rmtree(job['folder'], ignore_errors=True)


def is_batch(files, workflow):
    # merge takes all files at once, the others one by one
    return len(files) > 1 and not workflow.steps[0].find_tool().many


def start(tool, files, folder, options):
    name = ', '.join(files.values()) or getattr(options, 'url', '')
    job_id = str(uuid.uuid4())
    update(
        job_id,
        id=job_id,
        tool=tool,
        name=name,
        state='queued',
        progress='',
        folder=folder,
        error='',
        result='',
    )
    seconds = settings.JOB_SECONDS
    if tool == 'workflow' and is_batch(files, options):
        update(job_id, unit='file')
        seconds *= len(files)
    size = sum(os.path.getsize(path) for path in files)
    log.info('job %s queued, %s, %.1f MB', job_id, tool, size / 1024 / 1024)
    queue = Queue('paperkit', connection=connection)
    # without description rq writes file names and addresses to the log
    queue.enqueue_call(
        run,
        (job_id, tool, files, folder, options),
        job_id=job_id,
        description=tool,
        timeout=seconds,
        result_ttl=0,
    )
    return job_id
