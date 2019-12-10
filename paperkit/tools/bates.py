import os

from paperkit.tools.common import open_pdf
from paperkit.tools.stamp import PLACES, check_text, draw_at, stamp

SIZE = 10


def add_bates_numbers(inputs, outdir, prefix='', first=1, digits=6, place='bottom right'):
    """One running number over the pages of all files. Returns the new files."""
    if place not in PLACES:
        raise ValueError('this place does not exist')
    if not 1 <= digits <= 12:
        raise ValueError('digits must be between 1 and 12')
    prefix = check_text(prefix) if prefix.strip() else ''
    pages = [open_pdf(name).getNumPages() for name in inputs]
    if first < 0 or first + sum(pages) > 10 ** digits:
        raise ValueError(f'the numbers do not fit in {digits} digits')
    os.makedirs(outdir, exist_ok=True)
    files = []
    for name, count in zip(inputs, pages):
        def draw(page, total, width, height):
            text = f'{prefix}{first + page - 1:0{digits}}'
            return '0 g ' + draw_at(text, place, SIZE, width, height)
        files.append(os.path.join(outdir, f'{len(files) + 1}.pdf'))
        stamp(name, files[-1], draw)
        first += count
    return files
