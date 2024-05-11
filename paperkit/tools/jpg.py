import os

from pypdf import PageObject

from paperkit.tools.common import Progress, open_pdf, parse_pages, run_program

DPIS = (75, 150, 300)
MAX_PIXELS = 60 * 1000 * 1000


def check_size(page: PageObject, number: int, dpi: int) -> None:
    width = float(page.mediabox.width) / 72 * dpi
    height = float(page.mediabox.height) / 72 * dpi
    if abs(width * height) > MAX_PIXELS:
        raise ValueError(f'page {number} is too big for {dpi} dpi')


def pdf_to_jpg(
    name: str,
    outdir: str,
    dpi: int = 150,
    pages: str | None = None,
    progress: Progress | None = None,
) -> list[str]:
    if dpi not in DPIS:
        raise ValueError('dpi must be 75, 150 or 300')
    reader = open_pdf(name)
    total = len(reader.pages)
    wanted = sorted(parse_pages(pages, total)) if pages else range(1, total + 1)
    os.makedirs(outdir, exist_ok=True)
    files = []
    for done, number in enumerate(wanted, 1):
        check_size(reader.pages[number - 1], number, dpi)
        root = os.path.join(outdir, f'page-{number}')
        run_program(
            [
                'pdftoppm',
                '-jpeg',
                '-singlefile',
                '-r',
                str(dpi),
                '-f',
                str(number),
                '-l',
                str(number),
                name,
                root,
            ],
            name,
        )
        files.append(root + '.jpg')
        if progress:
            progress(done, len(wanted))
    return files
