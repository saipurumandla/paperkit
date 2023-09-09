import os
from typing import List

from pypdf import PdfWriter

from paperkit.tools.common import only_pages, open_pdf, save


def split(name: str, outdir: str, every: int = 1) -> List[str]:
    if every < 1:
        raise ValueError('need at least 1 page in each file')
    reader = open_pdf(name)
    base = os.path.splitext(os.path.basename(name))[0]
    total = len(reader.pages)
    os.makedirs(outdir, exist_ok=True)
    files: List[str] = []
    for start in range(0, total, every):
        writer = PdfWriter()
        with only_pages(reader, range(start + 1, start + every + 1)):
            for i in range(start, min(start + every, total)):
                writer.add_page(reader.pages[i])
        path = os.path.join(outdir, f'{base}-{len(files) + 1}.pdf')
        save(writer, path)
        files.append(path)
    return files
