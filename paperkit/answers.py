import os
from collections import namedtuple

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse
from starlette.datastructures import UploadFile

from paperkit.work import Upload

OPEN = ['GET', 'HEAD']
Form = namedtuple('Form', 'uploads fields files')


async def read_form(request: Request):
    try:
        form = await request.form()
    except (KeyError, TypeError, ValueError):
        raise HTTPException(400, 'cant read this upload, it is broken')
    uploads, fields, files = [], {}, {}
    for name, value in form.multi_items():
        if not isinstance(value, UploadFile):
            fields.setdefault(name, value)
        elif name == 'files':
            uploads.append(Upload(value.filename, value.file))
        else:
            files[name] = value.file
    return Form(uploads, fields, files)


class FileAnswer(FileResponse):
    chunk_size = 256 * 1024


def send_file(path):
    return FileAnswer(path, filename=os.path.basename(path),
                      headers={'Cache-Control': 'no-store'})
