import os

from redis import StrictRedis
from rq import Queue
from rq.exceptions import NoSuchJobError
from rq.job import Job

from paperkit import settings, tools
from paperkit.files import make_zip, user_message

connection = StrictRedis.from_url(settings.REDIS_URL)


def compress(files, folder, options):
    output = os.path.join(folder, 'compressed.pdf')
    tools.compress(list(files)[0], output, **options)
    return output


def extract_images(files, folder, options):
    path, name = list(files.items())[0]
    images = tools.extract_images(path, os.path.join(folder, 'images'))
    output = os.path.join(folder, 'images.zip')
    make_zip(images, output, name)
    return output


def web_page(files, folder, options):
    output = os.path.join(folder, 'page.pdf')
    tools.web_page_to_pdf(options['url'], output)
    return output


SLOW_TOOLS = {
    'compress': compress,
    'extract_images': extract_images,
    'web_page': web_page,
}


def run(tool, files, folder, options):
    try:
        return {'result': SLOW_TOOLS[tool](files, folder, options)}
    except ValueError as e:
        return {'error': user_message(e, files)}


def start(tool, files, folder, options):
    queue = Queue('paperkit', connection=connection)
    # without description rq writes file names and addresses to the log
    return queue.enqueue_call(run, (tool, files, folder, options), description=tool,
                              timeout=settings.JOB_SECONDS,
                              result_ttl=settings.KEEP_HOURS * 60 * 60)


def find(job_id):
    try:
        return Job.fetch(job_id, connection=connection)
    except NoSuchJobError:
        return None
