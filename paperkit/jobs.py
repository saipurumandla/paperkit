import os
import uuid

from redis import StrictRedis
from rq import Queue
from rq.exceptions import NoSuchJobError
from rq.job import Job
from rq.timeouts import JobTimeoutException

from paperkit import settings, tools
from paperkit.files import make_zip, user_message

BROKEN = 'something went wrong on the server'

connection = StrictRedis.from_url(settings.REDIS_URL)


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


def web_page(files, folder, options, progress):
    output = os.path.join(folder, 'page.pdf')
    tools.web_page_to_pdf(options['url'], output)
    return output


SLOW_TOOLS = {
    'compress': compress,
    'extract_images': extract_images,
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
    if job['state'] in ('queued', 'running') and is_lost(job_id):
        job.update(state='failed', error=BROKEN)
    return job


def is_lost(job_id):
    # a killed worker process cant write its own state
    try:
        return Job.fetch(job_id, connection=connection).is_failed
    except NoSuchJobError:
        return False


def run(job_id, tool, files, folder, options):
    def progress(done, total):
        update(job_id, progress=f'{done}/{total}')

    update(job_id, state='running')
    try:
        result = SLOW_TOOLS[tool](files, folder, options, progress)
    except ValueError as e:
        update(job_id, state='failed', error=user_message(e, files))
    except JobTimeoutException:
        update(job_id, state='failed', error='this takes too long, try a smaller file')
        raise
    except Exception:
        update(job_id, state='failed', error=BROKEN)
        raise
    else:
        update(job_id, state='done', result=result)


def start(tool, files, folder, options):
    name = ', '.join(files.values()) or options.get('url', '')
    job_id = str(uuid.uuid4())
    update(job_id, id=job_id, tool=tool, name=name, state='queued', progress='',
           error='', result='')
    queue = Queue('paperkit', connection=connection)
    # without description rq writes file names and addresses to the log
    queue.enqueue_call(run, (job_id, tool, files, folder, options), job_id=job_id,
                       description=tool, timeout=settings.JOB_SECONDS, result_ttl=0)
    return job_id
