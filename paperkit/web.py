import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from collections import OrderedDict

from flask import Flask, abort, jsonify, redirect, render_template, request, send_file, url_for
from redis.exceptions import ConnectionError as RedisDown

from paperkit import jobs, log, settings, tools
from paperkit.files import make_zip, user_message, zip_with_names

log.setup()
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = settings.MAX_MB * 1024 * 1024
PREFIX = 'paperkit-'
HOUR = 60 * 60
TITLES = {
    'blank': 'Drop blank pages',
    'compress': 'Compress',
    'extract_images': 'Extract images',
    'ocr': 'Ocr',
    'office': 'Office to pdf',
    'pdf_to_jpg': 'Pdf to jpg',
    'repair': 'Repair',
    'straighten': 'Straighten scans',
    'web_page': 'Web page to pdf',
}


def delete_old_files():
    oldest = time.time() - settings.KEEP_HOURS * HOUR
    for name in os.listdir(settings.FOLDER):
        path = os.path.join(settings.FOLDER, name)
        try:
            if name.startswith(PREFIX) and os.path.getmtime(path) < oldest:
                shutil.rmtree(path)
        except OSError as e:
            app.logger.warning('cant delete %s: %s', path, e)


def clean_forever():
    while True:
        delete_old_files()
        time.sleep(HOUR)


@app.context_processor
def for_templates():
    return {'keep_hours': settings.KEEP_HOURS}


@app.before_first_request
def start_cleaner():
    threading.Thread(target=clean_forever, daemon=True).start()


def is_pdf(start):
    return b'%PDF-' in start


def is_image(start):
    return start.startswith((b'\xff\xd8\xff', b'\x89PNG\r\n'))


def is_office(start):
    # docx and odt are zip files, doc is the old microsoft container
    return start.startswith((b'PK\x03\x04', b'\xd0\xcf\x11\xe0'))


def by_name(upload):
    # so 2.pdf comes before 10.pdf
    return [int(part) if part.isdigit() else part
            for part in re.split(r'(\d+)', upload.filename.lower())]


def save_uploads(folder, check, kind):
    """Returns path on our disk -> file name from the user."""
    files = OrderedDict()
    uploads = [u for u in request.files.getlist('files') if u.filename]
    for upload in sorted(uploads, key=by_name):
        start = upload.read(1024)
        upload.seek(0)
        if not check(start):
            raise ValueError('{} is not a {}'.format(upload.filename, kind))
        path = os.path.join(folder, uuid.uuid4().hex)
        upload.save(path)
        files[path] = upload.filename
    return files


def form_number(name):
    try:
        return int(request.form.get(name, ''))
    except ValueError:
        raise ValueError('{} must be a number'.format(name.replace('_', ' ')))


def form_length(name):
    try:
        return float((request.form.get(name) or '0').replace(',', '.'))
    except ValueError:
        raise ValueError('{} must be a number'.format(name))


def tool_page(template, work, least=1, check=is_pdf, kind='pdf file'):
    if request.method == 'GET':
        return render_template(template)
    folder = tempfile.mkdtemp(prefix=PREFIX, dir=settings.FOLDER)
    files = {}
    try:
        files = save_uploads(folder, check, kind)
        if len(files) < least:
            raise ValueError('choose at least {} files'.format(least) if least > 1
                             else 'choose a file first')
        output = work(files, folder)
    except ValueError as e:
        return render_template(template, error=user_message(e, files)), 400
    return send_file(output, as_attachment=True)


def slow_tool_page(template, tool, option_names=(), least=1, check=is_pdf, kind='pdf file'):
    if request.method == 'GET':
        return render_template(template)
    folder = tempfile.mkdtemp(prefix=PREFIX, dir=settings.FOLDER)
    try:
        files = save_uploads(folder, check, kind)
        if len(files) < least:
            raise ValueError('choose a file first')
        options = {name: request.form.get(name, '') for name in option_names}
        job_id = jobs.start(tool, files, folder, options)
    except ValueError as e:
        return render_template(template, error=e), 400
    return redirect(url_for('show_job', job_id=job_id), 303)


@app.route('/job/<job_id>')
def show_job(job_id):
    job = jobs.find(job_id)
    if job is None:
        abort(404)
    size = 0
    if job['state'] == 'done':
        if not os.path.exists(job['result']):
            abort(404)
        size = os.path.getsize(job['result'])
    return render_template('job.html', job=job, title=TITLES[job['tool']], size=size,
                           filename=os.path.basename(job['result']))


@app.route('/job/<job_id>/state')
def job_state(job_id):
    job = jobs.find(job_id)
    if job is None:
        return jsonify(state='gone'), 404
    return jsonify(state=job['state'], progress=job['progress'])


@app.route('/job/<job_id>/cancel', methods=['POST'])
def cancel_job(job_id):
    jobs.cancel(job_id)
    return redirect(url_for('show_job', job_id=job_id), 303)


@app.route('/job/<job_id>/file')
def job_file(job_id):
    job = jobs.find(job_id)
    if job is None or job['state'] != 'done' or not os.path.exists(job['result']):
        abort(404)
    return send_file(job['result'], as_attachment=True, cache_timeout=0)


@app.errorhandler(RedisDown)
def redis_down(e):
    app.logger.error('cant reach redis: %s', e)
    return render_template('switched_off.html'), 503


@app.errorhandler(404)
def not_found(e):
    return render_template('not_found.html'), 404


@app.route('/too-big')
@app.errorhandler(413)
def too_big(e=None):
    return render_template('too_big.html', limit=settings.MAX_MB), 413


@app.route('/')
def index():
    return render_template('index.html')


def look_at_file(look):
    with tempfile.TemporaryDirectory(prefix=PREFIX, dir=settings.FOLDER) as folder:
        files = {}
        try:
            files = save_uploads(folder, is_pdf, 'pdf file')
            if len(files) != 1:
                raise ValueError('send one file')
            return jsonify(look(list(files)[0]))
        except ValueError as e:
            return jsonify(error=user_message(e, files)), 400


@app.route('/page-count', methods=['POST'])
def page_count():
    return look_at_file(lambda name: {'pages': tools.open_pdf(name).getNumPages()})


@app.route('/merge', methods=['GET', 'POST'])
def merge():
    def work(files, folder):
        output = os.path.join(folder, 'merged.pdf')
        tools.merge(list(files), output)
        return output
    return tool_page('merge.html', work, least=2)


@app.route('/split', methods=['GET', 'POST'])
def split():
    def work(files, folder):
        path, name = list(files.items())[0]
        parts = tools.split(path, os.path.join(folder, 'pages'), form_number('pages'))
        output = os.path.join(folder, 'split.zip')
        make_zip(parts, output, name)
        return output
    return tool_page('split.html', work)


@app.route('/rotate', methods=['GET', 'POST'])
def rotate():
    def work(files, folder):
        output = os.path.join(folder, 'rotated.pdf')
        tools.rotate(list(files)[0], output, form_number('angle'), request.form.get('pages'))
        return output
    return tool_page('rotate.html', work)


@app.route('/remove', methods=['GET', 'POST'])
def remove():
    def work(files, folder):
        output = os.path.join(folder, 'removed.pdf')
        tools.remove(list(files)[0], output, request.form.get('pages', ''))
        return output
    return tool_page('remove.html', work)


@app.route('/reorder', methods=['GET', 'POST'])
def reorder():
    def work(files, folder):
        output = os.path.join(folder, 'reordered.pdf')
        tools.reorder(list(files)[0], output, request.form.get('order', ''))
        return output
    return tool_page('reorder.html', work)


@app.route('/crop', methods=['GET', 'POST'])
def crop():
    def work(files, folder):
        output = os.path.join(folder, 'cropped.pdf')
        margins = [form_length(side) for side in ('top', 'right', 'bottom', 'left')]
        tools.crop(list(files)[0], output, margins, request.form.get('pages'))
        return output
    return tool_page('crop.html', work)


@app.route('/images-to-pdf', methods=['GET', 'POST'])
def images_to_pdf():
    def work(files, folder):
        output = os.path.join(folder, 'images.pdf')
        tools.images_to_pdf(list(files), output, request.form.get('paper'))
        return output
    return tool_page('images_to_pdf.html', work, check=is_image, kind='jpg or png image')


@app.route('/extract-images', methods=['GET', 'POST'])
def extract_images():
    return slow_tool_page('extract_images.html', 'extract_images')


app.jinja_env.globals['ocr_languages'] = tools.ocr_languages


@app.route('/ocr', methods=['GET', 'POST'])
def ocr():
    return slow_tool_page('ocr.html', 'ocr', ['language'])


@app.route('/straighten', methods=['GET', 'POST'])
def straighten():
    return slow_tool_page('straighten.html', 'straighten')


@app.route('/blank', methods=['GET', 'POST'])
def blank():
    return slow_tool_page('blank.html', 'blank')


@app.route('/office', methods=['GET', 'POST'])
def office():
    return slow_tool_page('office.html', 'office', check=is_office,
                          kind='word, excel, powerpoint or libreoffice file')


@app.route('/pdf-to-jpg', methods=['GET', 'POST'])
def pdf_to_jpg():
    return slow_tool_page('pdf_to_jpg.html', 'pdf_to_jpg', ['dpi', 'pages'])


@app.route('/compress', methods=['GET', 'POST'])
def compress():
    return slow_tool_page('compress.html', 'compress', ['level'])


@app.route('/repair', methods=['GET', 'POST'])
def repair():
    return slow_tool_page('repair.html', 'repair')


@app.route('/watermark', methods=['GET', 'POST'])
def watermark():
    def work(files, folder):
        output = os.path.join(folder, 'watermark.pdf')
        tools.watermark(list(files)[0], output, request.form.get('text', ''),
                        request.form.get('place', 'across'), form_number('opacity'))
        return output
    return tool_page('watermark.html', work)


@app.route('/page-numbers', methods=['GET', 'POST'])
def page_numbers():
    def work(files, folder):
        output = os.path.join(folder, 'numbered.pdf')
        tools.add_page_numbers(list(files)[0], output, request.form.get('place'),
                               request.form.get('style'), form_number('first'),
                               form_number('from_page'))
        return output
    return tool_page('page_numbers.html', work)


@app.route('/bates', methods=['GET', 'POST'])
def bates():
    def work(files, folder):
        numbered = tools.add_bates_numbers(
            list(files), os.path.join(folder, 'numbered'), request.form.get('prefix', ''),
            form_number('first'), form_number('digits'), request.form.get('place'))
        output = os.path.join(folder, 'bates.zip')
        zip_with_names(numbered, output, files.values())
        return output
    return tool_page('bates.html', work)


@app.route('/password', methods=['GET', 'POST'])
def password():
    def work(files, folder):
        if request.form.get('password') != request.form.get('repeat'):
            raise ValueError('the two passwords are not the same')
        output = os.path.join(folder, 'locked.pdf')
        tools.add_password(list(files)[0], output, request.form.get('password'))
        return output
    return tool_page('password.html', work)


@app.route('/unlock', methods=['GET', 'POST'])
def unlock():
    def work(files, folder):
        output = os.path.join(folder, 'unlocked.pdf')
        tools.unlock(list(files)[0], output, request.form.get('password', ''))
        return output
    return tool_page('unlock.html', work)


@app.route('/hidden-data', methods=['GET', 'POST'])
def hidden_data():
    def work(files, folder):
        output = os.path.join(folder, 'clean.pdf')
        tools.remove_hidden_data(list(files)[0], output)
        return output
    return tool_page('hidden_data.html', work)


@app.route('/hidden-data/look', methods=['POST'])
def look_for_hidden_data():
    return look_at_file(lambda name: {'found': tools.find_hidden_data(name)})


@app.route('/web-page', methods=['GET', 'POST'])
def web_page():
    return slow_tool_page('web_page.html', 'web_page', ['url'], least=0)


if __name__ == '__main__':
    app.run()
