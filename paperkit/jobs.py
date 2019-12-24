import logging
import os
import re
import shutil
import signal
import threading
import time
import uuid
from contextlib import contextmanager

from redis import StrictRedis
from rq import Queue
from rq.exceptions import NoSuchJobError
from rq.job import Job
from rq.timeouts import JobTimeoutException

from paperkit import settings, tools
from paperkit.files import make_zip, user_message

BROKEN = 'something went wrong on the server'

log = logging.getLogger('paperkit')
connection = StrictRedis.from_url(settings.REDIS_URL)


def blank(files, folder, options, progress):
    output = os.path.join(folder, 'no-blank-pages.pdf')
    tools.drop_blank_pages(list(files)[0], output, progress)
    return output


def compress(files, folder, options, progress):
    output = os.path.join(folder, 'compressed.pdf')
    tools.compress(list(files)[0], output, options['level'], progress)
    return output


def extract_images(files, folder, options, progress):
    path, name = list(files.items())[0]
    images = tools.extract_images(path, os.path.join(folder, 'images'))
    output = os.path.join(folder, 'images.zip')
    make_zip(images, output, name)
    return output


def ocr(files, folder, options, progress):
    output = os.path.join(folder, 'searchable.pdf')
    tools.ocr(list(files)[0], output, options['language'], progress)
    return output


def office(files, folder, options, progress):
    converted = tools.office_to_pdf(list(files)[0], os.path.join(folder, 'office'))
    output = os.path.join(folder, 'document.pdf')
    os.rename(converted, output)
    return output


def pdf_to_jpg(files, folder, options, progress):
    path, name = list(files.items())[0]
    dpi = int(options['dpi']) if options['dpi'].isdecimal() else 0
    pages = tools.pdf_to_jpg(path, os.path.join(folder, 'pages'), dpi,
                             options['pages'], progress)
    if len(pages) == 1:
        return pages[0]
    output = os.path.join(folder, 'pages.zip')
    numbers = [re.search(r'(\d+)\.jpg$', page).group(1) for page in pages]
    make_zip(pages, output, name, numbers)
    return output


def repair(files, folder, options, progress):
    output = os.path.join(folder, 'repaired.pdf')
    tools.repair(list(files)[0], output)
    return output


def straighten(files, folder, options, progress):
    output = os.path.join(folder, 'straight.pdf')
    tools.straighten(list(files)[0], output, progress)
    return output


def web_page(files, folder, options, progress):
    output = os.path.join(folder, 'page.pdf')
    tools.web_page_to_pdf(options['url'], output)
    return output


SLOW_TOOLS = {
    'blank': blank,
    'compress': compress,
    'extract_images': extract_images,
    'ocr': ocr,
    'office': office,
    'pdf_to_jpg': pdf_to_jpg,
    'repair': repair,
    'straighten': straighten,
    'web_page': web_page,
}


def key(job_id):
    return f'paperkit:job:{job_id}'


def update(job_id, **fields):
    connection.hmset(key(job_id), fields)
    connection.expire(key(job_id), (settings.KEEP_HOURS + 1) * 60 * 60)


def find(job_id):
    saved = connection.hgetall(key(job_id))
    if not saved:
        return None
    job = {name.decode(): value.decode() for name, value in saved.items()}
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

    if is_canceled(job_id):
        raise Canceled()
    update(job_id, state='running')
    log.info('job %s started, %s', job_id, tool)
    start = time.monotonic()
    try:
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


def start(tool, files, folder, options):
    name = ', '.join(files.values()) or options.get('url', '')
    job_id = str(uuid.uuid4())
    update(job_id, id=job_id, tool=tool, name=name, state='queued', progress='',
           folder=folder, error='', result='')
    size = sum(os.path.getsize(path) for path in files)
    log.info('job %s queued, %s, %.1f MB', job_id, tool, size / 1024 / 1024)
    queue = Queue('paperkit', connection=connection)
    # without description rq writes file names and addresses to the log
    queue.enqueue_call(run, (job_id, tool, files, folder, options), job_id=job_id,
                       description=tool, timeout=settings.JOB_SECONDS, result_ttl=0)
    return job_id
