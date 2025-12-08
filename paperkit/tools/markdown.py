import re
from typing import NamedTuple

import fitz

from paperkit.tools.common import Progress, damaged, open_pdf, parse_pages
from paperkit.tools.word import has_text

FLAGS = fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES & ~fitz.TEXT_PRESERVE_LIGATURES
# everything that markdown would read as a command
SPECIAL = re.compile(r'([\\`*_\[\]<>|])')
LINE_START = re.compile(r'^(#{1,6}(?=\s|$)|[+=-](?=\s|$|-)|\d+(?=[.)]\s))')
BULLET = re.compile(r'^[•◦▪‣●○■∙·–*-]\s+')
NUMBER = re.compile(r'^(\d{1,3})[.)]\s+')


class Piece(NamedTuple):
    text: str
    bold: bool = False
    italic: bool = False
    mono: bool = False


def read_piece(span: dict) -> Piece:
    return Piece(
        span['text'].replace('\xa0', ' '),
        bool(span['flags'] & fitz.TEXT_FONT_BOLD),
        bool(span['flags'] & fitz.TEXT_FONT_ITALIC),
        bool(span['flags'] & fitz.TEXT_FONT_MONOSPACED),
    )


def join_pieces(pieces: list[Piece]) -> list[Piece]:
    """Puts neighbours with the same look together."""
    joined: list[Piece] = []
    for piece in pieces:
        if joined and (joined[-1][1:] == piece[1:] or not piece.text.strip()):
            joined[-1] = joined[-1]._replace(text=joined[-1].text + piece.text)
        else:
            joined.append(piece)
    return joined


def add_line(pieces: list[Piece], line: list[Piece]) -> None:
    """Puts the next line behind the others, and a word cut at the end together."""
    if pieces and line:
        last, text = pieces[-1], line[0].text
        if re.search(r'\w-$', last.text):
            # agree-ment is one word, Baden-Baden keeps its line
            if text[:1].islower():
                pieces[-1] = last._replace(text=last.text[:-1])
        else:
            pieces[-1] = last._replace(text=last.text.rstrip() + ' ')
    pieces += line


def escape(text: str) -> str:
    return SPECIAL.sub(r'\\\1', text)


def write_piece(piece: Piece) -> str:
    words = piece.text.strip()
    if not words:
        return piece.text
    before, after = piece.text.split(words, 1)
    if piece.mono and '`' not in words:
        words = f'`{words}`'
    else:
        words = escape(words)
        if piece.bold:
            words = f'**{words}**'
        if piece.italic:
            words = f'*{words}*'
    return before + words + after


def write_text(pieces: list[Piece]) -> str:
    text = ''.join(write_piece(piece) for piece in join_pieces(pieces))
    text = re.sub(r'\s+', ' ', text).strip()
    return LINE_START.sub(r'\\\1', text) if not text[:1].isdigit() else text


def text_of(line: list[Piece]) -> str:
    return ''.join(piece.text for piece in line)


def drop_start(line: list[Piece], count: int) -> list[Piece]:
    """The line without its first letters, they were the sign of a list."""
    rest = []
    for piece in line:
        rest.append(piece._replace(text=piece.text[count:]))
        count = max(0, count - len(piece.text))
    return rest


def write_block(lines: list[list[Piece]]) -> str:
    if all(piece.mono for line in lines for piece in line if piece.text.strip()):
        code = '\n'.join(text_of(line).rstrip() for line in lines)
        return f'```\n{code}\n```'
    items: list[tuple[str, list[Piece]]] = []
    for line in lines:
        text = text_of(line)
        bullet, number = BULLET.match(text), NUMBER.match(text)
        if bullet:
            items.append(('- ', drop_start(line, bullet.end())))
        elif number and (not items or items[-1][0]):
            items.append((f'{number[1]}. ', drop_start(line, number.end())))
        elif items:
            add_line(items[-1][1], line)
        else:
            items.append(('', list(line)))
    return '\n'.join(sign + write_text(pieces) for sign, pieces in items)


def read_lines(block: dict) -> list[list[Piece]]:
    """Pieces on the same height are one line, also when the pdf has them apart."""
    lines, bottom = [], None
    for line in block['lines']:
        pieces = [read_piece(span) for span in line['spans'] if span['text']]
        if not pieces or not text_of(pieces).strip():
            continue
        middle = (line['bbox'][1] + line['bbox'][3]) / 2
        if bottom is not None and middle < bottom:
            lines[-1] += [Piece(' '), *pieces]
        else:
            lines.append(pieces)
            bottom = line['bbox'][3]
    return lines


def write_page(page: fitz.Page) -> str:
    blocks = [read_lines(block) for block in page.get_text('dict', flags=FLAGS)['blocks']]
    parts: list[str] = []
    for lines in blocks:
        if not lines:
            continue
        text = write_block(lines)
        # the points of a list are often blocks of their own
        apart = not (parts and is_list(parts[-1]) and is_list(text))
        parts.append(('\n' if parts and apart else '') + text)
    return '\n'.join(parts)


def is_list(text: str) -> bool:
    return bool(re.match(r'\n?(- |\d{1,3}\. )', text))


def pdf_to_markdown(
    name: str, output: str, pages: str | None = None, progress: Progress | None = None
) -> dict[int, str]:
    """Writes one .md file and gives back the text of every page."""
    total = len(open_pdf(name).pages)
    wanted = sorted(parse_pages(pages, total)) if pages else range(1, total + 1)
    texts = {}
    try:
        if not has_text(name):
            raise ValueError('there is no text in this file, use ocr first')
        with fitz.open(name) as doc:
            for done, number in enumerate(wanted, 1):
                texts[number] = write_page(doc[number - 1])
                if progress:
                    progress(done, len(wanted))
    except ValueError:
        raise
    except Exception:
        raise damaged(name)
    with open(output, 'w', encoding='utf-8') as f:
        f.write('\n\n'.join(text for text in texts.values() if text) + '\n')
    return texts
