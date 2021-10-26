import os
from typing import List

from PyPDF2 import PdfFileWriter

from paperkit.tools.common import only_pages, open_pdf, save


def split(name: str, outdir: str, every: int = 1) -> List[str]:
    if every < 1:
        raise ValueError('need at least 1 page in each file')
    reader = open_pdf(name)
    base = os.path.splitext(os.path.basename(name))[0]
    total = reader.getNumPages()
    os.makedirs(outdir, exist_ok=True)
    files: List[str] = []
    for start in range(0, total, every):
        writer = PdfFileWriter()
        for i in range(start, min(start + every, total)):
            writer.addPage(reader.getPage(i))
        path = os.path.join(outdir, f'{base}-{len(files) + 1}.pdf')
        with only_pages(reader, range(start + 1, start + every + 1)):
            save(writer, path)
        files.append(path)
    return files
