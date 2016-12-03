import os
import re
import tempfile
import uuid

from flask import Flask, render_template, request, send_file

from paperkit import tools

app = Flask(__name__)


def by_name(upload):
    # so 2.pdf comes before 10.pdf
    return [int(part) if part.isdigit() else part
            for part in re.split(r'(\d+)', upload.filename.lower())]


@app.route('/', methods=['GET', 'POST'])
def merge():
    if request.method == 'GET':
        return render_template('merge.html')
    uploads = [u for u in request.files.getlist('files') if u.filename]
    if len(uploads) < 2:
        return render_template('merge.html', error='choose at least 2 files'), 400
    folder = tempfile.mkdtemp(prefix='paperkit-')
    inputs = []
    names = {}
    for upload in sorted(uploads, key=by_name):
        name = uuid.uuid4().hex + '.pdf'
        upload.save(os.path.join(folder, name))
        inputs.append(os.path.join(folder, name))
        names[name] = upload.filename
    output = os.path.join(folder, 'merged.pdf')
    try:
        tools.merge(inputs, output)
    except ValueError as e:
        error = str(e)
        for name in names:
            error = error.replace(name, names[name])
        return render_template('merge.html', error=error), 400
    return send_file(output, as_attachment=True)


if __name__ == '__main__':
    app.run()
