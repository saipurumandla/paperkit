import os

from paperkit.tools.common import open_pdf, run_program

DPI = 150
MAX_PIXELS = 60 * 1000 * 1000


def check_size(page, number):
    width = float(page.mediaBox.getWidth()) / 72 * DPI
    height = float(page.mediaBox.getHeight()) / 72 * DPI
    if abs(width * height) > MAX_PIXELS:
        raise ValueError(f'page {number} is too big for a jpg')


def pdf_to_jpg(name, outdir, progress=None):
    reader = open_pdf(name)
    total = reader.getNumPages()
    os.makedirs(outdir, exist_ok=True)
    files = []
    for number in range(1, total + 1):
        check_size(reader.getPage(number - 1), number)
        root = os.path.join(outdir, f'page-{number}')
        run_program(['pdftoppm', '-jpeg', '-singlefile', '-r', str(DPI),
                     '-f', str(number), '-l', str(number), name, root], name)
        files.append(root + '.jpg')
        if progress:
            progress(number, total)
    return files
