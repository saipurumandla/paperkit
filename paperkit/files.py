import os
import zipfile

from werkzeug.utils import secure_filename


def make_zip(paths, output, upload_name):
    base = secure_filename(os.path.splitext(upload_name)[0]) or 'file'
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
        for number, path in enumerate(paths, 1):
            z.write(path, f'{base}-{number}{os.path.splitext(path)[1]}')


def user_message(error, files):
    message = str(error)
    for path, name in files.items():
        message = message.replace(os.path.basename(path), name)
    return message
