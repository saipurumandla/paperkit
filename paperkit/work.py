import os
import re
import shutil
import tempfile
import uuid
from collections import namedtuple

from paperkit import child, jobs, options, settings
from paperkit.ask.client import check_model
from paperkit.catalog import TOOLS
from paperkit.files import user_message
from paperkit.quick import QUICK_TOOLS
from paperkit.views import load_view
from paperkit.workflows.model import read_workflow

PREFIX = 'paperkit-'
Upload = namedtuple('Upload', 'filename file')

# a key file or the picture of a signature
MAX_EXTRA = 900 * 1024
MOST_FILES = 100


def new_folder():
    return tempfile.mkdtemp(prefix=PREFIX, dir=settings.FOLDER)


def is_pdf(start):
    return b'%PDF-' in start


def is_image(start):
    return start.startswith((b'\xff\xd8\xff', b'\x89PNG\r\n'))


def is_office(start):
    # docx and odt are zip files, doc is the old microsoft container
    return start.startswith((b'PK\x03\x04', b'\xd0\xcf\x11\xe0'))


KINDS = {
    'pdf': (is_pdf, 'pdf file'),
    'image': (is_image, 'jpg or png image'),
    'office': (is_office, 'word, excel, powerpoint or libreoffice file'),
}


def by_name(upload):
    # so 2.pdf comes before 10.pdf
    return [
        int(part) if part.isdigit() else part
        for part in re.split(r'(\d+)', upload.filename.lower())
    ]


def save_uploads(uploads, folder, tool):
    """Returns path on our disk -> file name from the user."""
    files = {}
    uploads = [u for u in uploads if u.filename]
    if len(uploads) < tool.least:
        raise ValueError(
            f'choose at least {tool.least} files' if tool.least > 1 else 'choose a file first'
        )
    if len(uploads) > 1 and not tool.many:
        raise ValueError('choose only one file')
    if tool.ordered and len(uploads) > tool.least:
        raise ValueError(f'choose only {tool.least} files')
    for upload in uploads if tool.ordered else sorted(uploads, key=by_name):
        check, kind = KINDS[tool.kind]
        start = upload.file.read(1024)
        upload.file.seek(0)
        if not check(start):
            raise ValueError(f'{upload.filename} is not a {kind}')
        path = os.path.join(folder, uuid.uuid4().hex)
        with open(path, 'wb') as f:
            shutil.copyfileobj(upload.file, f)
        files[path] = upload.filename
    return files


def read_options(form, tool):
    values = dict(form.fields)
    for name, file in form.files.items():
        if name not in tool.extra:
            raise ValueError(f'{name} is not an option of this tool')
        # a private key stays in memory, it is never written into the folder
        values[name] = file.read(MAX_EXTRA + 1)
        if len(values[name]) > MAX_EXTRA:
            raise ValueError(f'the {name} file is too big')
    return options.read_options(tool.options, values)


def run_quick_tool(tool, form):
    folder = new_folder()
    files = {}
    try:
        files = save_uploads(form.uploads, folder, tool)
        output = child.run(QUICK_TOOLS[tool.name], files, folder, read_options(form, tool))
    except ValueError as e:
        raise ValueError(user_message(e, files))
    return output


def start_slow_tool(tool, form):
    if tool.model:
        check_model()
    folder = new_folder()
    files = save_uploads(form.uploads, folder, tool)
    return jobs.start(tool.name, files, folder, read_options(form, tool))


def start_workflow(form):
    workflow = read_workflow(form.fields.get('workflow', ''))
    if any(step.find_tool().model for step in workflow.steps):
        check_model()
    folder = new_folder()
    first = workflow.steps[0].find_tool()
    if len(form.uploads) > MOST_FILES:
        raise ValueError(f'a workflow can have {MOST_FILES} files')
    files = save_uploads(form.uploads, folder, first._replace(many=first.least > 0))
    return jobs.start('workflow', files, folder, workflow)


def start_again(job, values):
    """Same tool and same file, only with other options."""
    tool = TOOLS[job['tool']]
    if tool.model:
        check_model()
    chosen = options.read_options(tool.options, values)
    folder = new_folder()
    path = shutil.copy(load_view(job['folder'])['path'], folder)
    return jobs.start(tool.name, {path: job['name']}, folder, chosen)
