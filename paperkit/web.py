import os
import re
import shutil
import tempfile
import threading
import time
import uuid
import zipfile
from collections import OrderedDict

from flask import Flask, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

from paperkit import settings, tools

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = settings.MAX_MB * 1024 * 1024
PREFIX = 'paperkit-'
HOUR = 60 * 60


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


def make_zip(paths, output, upload_name):
    base = secure_filename(os.path.splitext(upload_name)[0]) or 'file'
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
        for number, path in enumerate(paths, 1):
            z.write(path, '{}-{}{}'.format(base, number, os.path.splitext(path)[1]))


def form_number(name):
    try:
        return int(request.form.get(name, ''))
    except ValueError:
        raise ValueError('{} must be a number'.format(name))


def user_message(error, files):
    message = str(error)
    for path, name in files.items():
        message = message.replace(os.path.basename(path), name)
    return message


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


@app.route('/too-big')
@app.errorhandler(413)
def too_big(e=None):
    return render_template('too_big.html', limit=settings.MAX_MB), 413


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/page-count', methods=['POST'])
def page_count():
    with tempfile.TemporaryDirectory(prefix=PREFIX, dir=settings.FOLDER) as folder:
        files = {}
        try:
            files = save_uploads(folder, is_pdf, 'pdf file')
            if len(files) != 1:
                raise ValueError('send one file')
            return jsonify(pages=tools.open_pdf(list(files)[0]).getNumPages())
        except ValueError as e:
            return jsonify(error=user_message(e, files)), 400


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


@app.route('/images-to-pdf', methods=['GET', 'POST'])
def images_to_pdf():
    def work(files, folder):
        output = os.path.join(folder, 'images.pdf')
        tools.images_to_pdf(list(files), output, request.form.get('paper'))
        return output
    return tool_page('images_to_pdf.html', work, check=is_image, kind='jpg or png image')


@app.route('/extract-images', methods=['GET', 'POST'])
def extract_images():
    def work(files, folder):
        path, name = list(files.items())[0]
        images = tools.extract_images(path, os.path.join(folder, 'images'))
        output = os.path.join(folder, 'images.zip')
        make_zip(images, output, name)
        return output
    return tool_page('extract_images.html', work)


@app.route('/compress', methods=['GET', 'POST'])
def compress():
    def work(files, folder):
        output = os.path.join(folder, 'compressed.pdf')
        tools.compress(list(files)[0], output, request.form.get('level', 'normal'))
        return output
    return tool_page('compress.html', work)


@app.route('/password', methods=['GET', 'POST'])
def password():
    def work(files, folder):
        if request.form.get('password') != request.form.get('repeat'):
            raise ValueError('the two passwords are not the same')
        output = os.path.join(folder, 'locked.pdf')
        tools.add_password(list(files)[0], output, request.form.get('password'))
        return output
    return tool_page('password.html', work)


@app.route('/web-page', methods=['GET', 'POST'])
def web_page():
    def work(files, folder):
        output = os.path.join(folder, 'page.pdf')
        tools.web_page_to_pdf(request.form.get('url', ''), output)
        return output
    return tool_page('web_page.html', work, least=0)


if __name__ == '__main__':
    app.run()
