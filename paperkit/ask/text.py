import re
from typing import NamedTuple

import fitz

from paperkit import settings
from paperkit.tools.common import damaged, open_pdf, parse_pages

# a part of the context is for the rules and the answer
ROOM = 0.7
# about right for english and german, other alphabets have more bytes for a letter
BYTES_PER_TOKEN = 3


class Page(NamedTuple):
    number: int
    text: str


def read_pages(name: str, wanted: str | None = None) -> list[Page]:
    """The text of every page that has some, with its real page number."""
    total = len(open_pdf(name).pages)
    numbers = parse_pages(wanted, total) if wanted else range(1, total + 1)
    flags = fitz.TEXTFLAGS_TEXT & ~fitz.TEXT_PRESERVE_LIGATURES
    try:
        with fitz.open(name) as doc:
            texts = [(number, doc[number - 1].get_text(flags=flags)) for number in sorted(numbers)]
    except Exception:
        raise damaged(name)
    pages = [Page(number, clean(text)) for number, text in texts if text.strip()]
    if not pages:
        raise ValueError('there is no text in this file, use ocr first')
    return pages


def pages_without_text(name: str, pages: list[Page], wanted: str | None = None) -> list[int]:
    """Scanned pages, the model never saw them."""
    total = len(open_pdf(name).pages)
    numbers = parse_pages(wanted, total) if wanted else set(range(1, total + 1))
    return sorted(numbers - {page.number for page in pages})


def clean(text: str) -> str:
    text = re.sub(r'[ \t\xa0]+', ' ', text)
    # nobody can write a wrong page number into the document this way
    text = re.sub(r'<(?=\s*/?\s*page)', '(', text, flags=re.IGNORECASE)
    return re.sub(r'\s*\n\s*', '\n', text).strip()


def write_pages(pages: list[Page]) -> str:
    return '\n'.join(f'<page number="{page.number}">\n{page.text}\n</page>' for page in pages)


def room() -> int:
    """How many bytes of text fit into one question."""
    return int(settings.CONTEXT * ROOM * BYTES_PER_TOKEN)


def cut(page: Page, most: int) -> list[Page]:
    parts, text = [], page.text
    while len(text.encode()) > most:
        piece = text.encode()[:most].decode(errors='ignore')
        end = max(piece.rfind('\n'), piece.rfind('. ') + 1)
        end = end if end > len(piece) // 2 else len(piece)
        parts.append(Page(page.number, text[:end].strip()))
        text = text[end:].strip()
    return [*parts, Page(page.number, text)] if text else parts


def split_pages(pages: list[Page], most: int | None = None) -> list[list[Page]]:
    """Groups of pages that fit into one question. A very long page is cut in pieces."""
    most = most or room()
    groups: list[list[Page]] = []
    size = 0
    for page in pages:
        for piece in cut(page, most):
            more = len(write_pages([piece]).encode())
            if not groups or size + more > most:
                groups.append([])
                size = 0
            groups[-1].append(piece)
            size += more
    return groups
