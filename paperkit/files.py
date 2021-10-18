import os
import re
import unicodedata
import zipfile


def safe_name(name):
    """Only letters, numbers and _.- so it is safe in every zip program."""
    name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode()
    name = '_'.join(re.split(r'[\s/]+', name))
    return re.sub(r'[^\w.-]', '', name).strip('._')


def make_zip(paths, output, upload_name, numbers=None):
    base = safe_name(os.path.splitext(upload_name)[0]) or 'file'
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
        for number, path in zip(numbers or range(1, len(paths) + 1), paths):
            z.write(path, f'{base}-{number}{os.path.splitext(path)[1]}')


def zip_with_names(paths, output, names):
    used = set()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z:
        for path, name in zip(paths, names):
            base, extension = os.path.splitext(safe_name(name) or 'file.pdf')
            name, number = base + extension, 2
            while name.lower() in used:
                name, number = f'{base}-{number}{extension}', number + 1
            used.add(name.lower())
            z.write(path, name)


def user_message(error, files):
    message = str(error)
    for path, name in files.items():
        message = message.replace(os.path.basename(path), name)
    return message
