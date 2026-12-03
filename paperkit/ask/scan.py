import re

import fitz

from paperkit import settings
from paperkit.ask.client import check_model, read_picture
from paperkit.tools.common import NothingToDo, Progress, check_output, damaged, open_pdf

# pixels of the longer side, small letters need them
SIZE = 2400
LINE = 1.3
INVISIBLE = 3


def take_picture(page: fitz.Page) -> bytes:
    zoom = SIZE / max(page.rect.width, page.rect.height)
    return page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False).tobytes('jpeg')


def clean(text: str) -> str:
    """The model writes markdown for bold words and titles."""
    text = re.sub(r'\*\*|__|```\w*', '', text)
    text = re.sub(r'^#{1,6} ', '', text, flags=re.MULTILINE)
    return re.sub(r'\n{2,}', '\n', text).strip()


def write_hidden(page: fitz.Page, text: str, font: fitz.Font) -> None:
    """The model does not say where a word is, so the lines only go from the top to the bottom."""
    lines = text.split('\n')
    turn = page.rotation
    page.set_rotation(0)
    area = page.rect
    height = area.height / (len(lines) + 1)
    writer = fitz.TextWriter(area)
    for number, line in enumerate(lines, 1):
        wide = max(font.text_length(line, 1), 0.1)
        size = max(0.5, min(height / LINE, area.width * 0.9 / wide))
        place = area.x0 + area.width * 0.05, area.y0 + number * height
        writer.append(place, line, font, size)
    writer.write_text(page, render_mode=INVISIBLE)
    page.set_rotation(turn)


def read_scan(name: str, output: str, progress: Progress | None = None) -> None:
    """Like ocr, but a local vision model reads the pages."""
    check_output([name], output)
    open_pdf(name)
    check_model(settings.VISION_MODEL)
    try:
        with fitz.open(name) as doc:
            scans = [page.number for page in doc if not page.get_text().strip()]
            if not scans:
                raise NothingToDo('found no scanned page without text in this file')
            # it has letters of almost all languages
            font = fitz.Font('cjk')
            for done, number in enumerate(scans):
                if progress:
                    progress(done, len(scans))
                text = clean(read_picture(take_picture(doc[number])))
                if text:
                    write_hidden(doc[number], text, font)
            doc.subset_fonts()
            doc.save(output, garbage=3, deflate=True)
    except ValueError:
        raise
    except RuntimeError:
        raise damaged(name)
