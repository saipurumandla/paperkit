import os
import zipfile

from werkzeug.utils import secure_filename


def make_zip(paths, output, upload_name, numbers=None):
    base = secure_filename(os.path.splitext(upload_name)[0]) or 'file'
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
        for number, path in zip(numbers or range(1, len(paths) + 1), paths):
            z.write(path, f'{base}-{number}{os.path.splitext(path)[1]}')


def user_message(error, files):
    message = str(error)
    for path, name in files.items():
        message = message.replace(os.path.basename(path), name)
    return message
