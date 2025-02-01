import os
import re
from collections import OrderedDict
from io import BytesIO

import pikepdf

from paperkit.tools.common import check_header, check_output, open_pdf

OBJECT = re.compile(rb'(?<!\d)(\d{1,9}) {1,3}(\d{1,5}) {1,3}obj\b')
MAX_OBJECT = 10000
# the file is maybe cut in the middle of a stream
END = b'\nendstream\nendobj\n'


def find_objects(data: bytes, kind: bytes) -> list[str]:
    """Numbers of all objects with this /Type, like '12 0'."""
    pattern = re.compile(rb'/Type\s{0,9}/' + kind + rb'(?![A-Za-z])')
    found = []
    for match in OBJECT.finditer(data):
        text = data[match.end() : match.end() + MAX_OBJECT]
        text = re.split(rb'endobj|stream|\d obj\b', text, maxsplit=1)[0]
        if pattern.search(text):
            found.append(f'{int(match.group(1))} {int(match.group(2))}')
    return list(OrderedDict.fromkeys(found))


def with_trailer(data: bytes) -> bytes | None:
    catalogs = find_objects(data, rb'Catalog')
    if not catalogs:
        return None
    return data + END + f'trailer\n<< /Root {catalogs[-1]} R >>\n'.encode()


def with_new_page_list(data: bytes) -> bytes | None:
    pages = find_objects(data, rb'Page')
    if not pages:
        return None
    number = max(int(match.group(1)) for match in OBJECT.finditer(data)) + 1
    kids = ' '.join(f'{page} R' for page in pages)
    return (
        data
        + END
        + (
            f'{number} 0 obj\n<< /Type /Pages /Count {len(pages)} /Kids [ {kids} ] >>\nendobj\n'
            f'{number + 1} 0 obj\n<< /Type /Catalog /Pages {number} 0 R >>\nendobj\n'
            f'trailer\n<< /Root {number + 1} 0 R >>\n'
        ).encode()
    )


def save_pages(data: bytes, output: str) -> int:
    """Returns how many pages are saved, 0 when this data is not enough."""
    try:
        pdf = pikepdf.open(BytesIO(data))
        pdf.save(output, fix_metadata_version=False)
        return len(open_pdf(output).pages)
    except pikepdf.PasswordError:
        raise
    except (pikepdf.PdfError, RuntimeError, ValueError, TypeError, KeyError):
        return 0


def repair(name: str, output: str) -> None:
    check_header(name)
    check_output([name], output)
    with open(name, 'rb') as f:
        data = f.read()
    try:
        for change in (lambda data: data, with_trailer, with_new_page_list):
            changed = change(data)
            if changed and save_pages(changed, output):
                return
    except pikepdf.PasswordError:
        raise ValueError(f'{os.path.basename(name)} has a password')
    if os.path.exists(output):
        os.remove(output)
    raise ValueError(f'{os.path.basename(name)} is too damaged, no page could be saved')
