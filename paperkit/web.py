import os
import re
import tempfile
import uuid
from collections import OrderedDict

from flask import Flask, render_template, request, send_file

from paperkit import tools

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024


def by_name(upload):
    # so 2.pdf comes before 10.pdf
    return [int(part) if part.isdigit() else part
            for part in re.split(r'(\d+)', upload.filename.lower())]


def save_uploads(folder):
    """Returns path on our disk -> file name from the user."""
    files = OrderedDict()
    uploads = [u for u in request.files.getlist('files') if u.filename]
    for upload in sorted(uploads, key=by_name):
        start = upload.read(1024)
        upload.seek(0)
        if b'%PDF-' not in start:
            raise ValueError('{} is not a pdf file'.format(upload.filename))
        path = os.path.join(folder, uuid.uuid4().hex + '.pdf')
        upload.save(path)
        files[path] = upload.filename
    return files


def tool_page(template, work, least=1):
    if request.method == 'GET':
        return render_template(template)
    folder = tempfile.mkdtemp(prefix='paperkit-')
    files = {}
    try:
        files = save_uploads(folder)
        if len(files) < least:
            raise ValueError('choose at least {} files'.format(least) if least > 1
                             else 'choose a file first')
        output = work(list(files), folder)
    except ValueError as e:
        error = str(e)
        for path, name in files.items():
            error = error.replace(os.path.basename(path), name)
        return render_template(template, error=error), 400
    return send_file(output, as_attachment=True)


@app.errorhandler(413)
def too_big(e):
    limit = app.config['MAX_CONTENT_LENGTH'] // (1024 * 1024)
    return render_template('too_big.html', limit=limit), 413


@app.route('/', methods=['GET', 'POST'])
def merge():
    def work(inputs, folder):
        output = os.path.join(folder, 'merged.pdf')
        tools.merge(inputs, output)
        return output
    return tool_page('merge.html', work, least=2)


if __name__ == '__main__':
    app.run()
