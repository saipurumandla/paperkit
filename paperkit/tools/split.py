import os

from PyPDF2 import PdfFileWriter

from paperkit.tools.common import open_pdf, save


def split(name, outdir, every=1):
    if every < 1:
        raise ValueError('need at least 1 page in each file')
    reader = open_pdf(name)
    base = os.path.splitext(os.path.basename(name))[0]
    total = reader.getNumPages()
    os.makedirs(outdir, exist_ok=True)
    files = []
    for start in range(0, total, every):
        writer = PdfFileWriter()
        for i in range(start, min(start + every, total)):
            writer.addPage(reader.getPage(i))
        path = os.path.join(outdir, f'{base}-{len(files) + 1}.pdf')
        save(writer, path)
        files.append(path)
    return files
