import re
from collections import Counter
from collections.abc import Iterable, Iterator
from itertools import groupby
from typing import NamedTuple

import fitz

from paperkit.tools.common import Progress, damaged, open_pdf, parse_pages
from paperkit.tools.tables import clean
from paperkit.tools.word import has_text

FLAGS = fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES & ~fitz.TEXT_PRESERVE_LIGATURES
# everything that markdown would read as a command
SPECIAL = re.compile(r'([\\`*_\[\]<>|])')
LINE_START = re.compile(r'^(#{1,6}(?=\s|$)|[+=-](?=\s|$|-)|\d+(?=[.)]\s))')
BULLET = re.compile(r'^[•◦▪‣●○■∙·–*-]\s+')
NUMBER = re.compile(r'^(\d{1,3})[.)]\s+')


# letters have to be this much bigger than the normal text to be a title
BIGGER = 1.15
LONGEST_TITLE = 160
LONGEST_BOLD_TITLE = 80
DEEPEST = 6


class Piece(NamedTuple):
    text: str
    bold: bool = False
    italic: bool = False
    mono: bool = False
    size: int = 0


Line = list[Piece]


class MarkdownTable(NamedTuple):
    box: fitz.Rect
    rows: list[list[str]]


def read_piece(span: dict) -> Piece:
    return Piece(
        span['text'].replace('\xa0', ' '),
        bool(span['flags'] & fitz.TEXT_FONT_BOLD),
        bool(span['flags'] & fitz.TEXT_FONT_ITALIC),
        bool(span['flags'] & fitz.TEXT_FONT_MONOSPACED),
        round(span['size']),
    )


def join_pieces(pieces: list[Piece]) -> list[Piece]:
    """Puts neighbours with the same look together."""
    joined: list[Piece] = []
    for piece in pieces:
        if joined and (joined[-1][1:4] == piece[1:4] or not piece.text.strip()):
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


def write_lines(lines: list[Line]) -> str:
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


def read_lines(block: dict, tables: list[MarkdownTable]) -> Iterator[Line | MarkdownTable]:
    """Pieces on the same height are one line, also when the pdf has them apart."""
    current: Line = []
    bottom = None
    for line in block['lines']:
        pieces = [read_piece(span) for span in line['spans'] if span['text']]
        if not text_of(pieces).strip():
            continue
        left, top, right, end = line['bbox']
        middle = fitz.Point((left + right) / 2, (top + end) / 2)
        table = next((table for table in tables if middle in table.box), None)
        if bottom is not None and (table or middle.y >= bottom):
            yield current
            bottom = None
        if table:
            yield table
        elif bottom is None:
            current, bottom = pieces, end
        else:
            current += [Piece(' '), *pieces]
    if bottom is not None:
        yield current


def find_tables(page: fitz.Page) -> list[MarkdownTable]:
    tables = []
    for found in page.find_tables().tables:
        rows = clean(found.extract())
        # one column is a box around text
        if len(rows) > 1 and len(rows[0]) > 1:
            tables.append(MarkdownTable(fitz.Rect(found.bbox), rows))
    return tables


def write_table(rows: list[list[str]]) -> str:
    lines = ['| ' + ' | '.join(escape(cell) for cell in row) + ' |' for row in rows]
    lines.insert(1, '|' + ' --- |' * len(rows[0]))
    return '\n'.join(lines)


def find_levels(doc: fitz.Document, numbers: Iterable[int]) -> dict[int, int]:
    """Size of the letters -> depth of the title. The size with the most letters is normal."""
    letters: Counter[int] = Counter()
    for number in numbers:
        for block in doc[number - 1].get_text('dict', flags=FLAGS)['blocks']:
            for line in block['lines']:
                for span in line['spans']:
                    letters[round(span['size'])] += len(span['text'].strip())
    normal = max(letters, key=lambda size: letters[size]) if letters else 0
    sizes = sorted((size for size in letters if size >= normal * BIGGER), reverse=True)
    return {normal: 0, **{size: min(depth, DEEPEST) for depth, size in enumerate(sizes, 1)}}


def title_depth(line: Line, levels: dict[int, int]) -> int:
    """0 is normal text."""
    text = text_of(line).strip()
    used = [piece for piece in line if piece.text.strip()]
    if len(text) > LONGEST_TITLE or not re.search(r'[^\W\d_]', text) or used[0].mono:
        return 0
    depth = min(levels.get(piece.size, 0) for piece in used)
    if depth:
        return depth
    bold = all(piece.bold for piece in used) and used[0].size >= min(levels)
    if bold and len(text) <= LONGEST_BOLD_TITLE and text[-1] not in '.:,;' and not is_bullet(text):
        return min(max(levels.values()) + 1, DEEPEST)
    return 0


def is_bullet(text: str) -> bool:
    return bool(BULLET.match(text))


def write_title(lines: list[Line], depth: int) -> str:
    pieces: list[Piece] = []
    for line in lines:
        add_line(pieces, [piece._replace(bold=False) for piece in line])
    text = re.sub(r'\s+', ' ', ''.join(write_piece(piece) for piece in join_pieces(pieces)))
    return f'{"#" * depth} {text.strip()}'


def write_block(lines: list[Line], levels: dict[int, int]) -> Iterator[str]:
    """A block can begin with a title and go on with normal text."""
    for depth, group in groupby(lines, lambda line: title_depth(line, levels)):
        yield write_title(list(group), depth) if depth else write_lines(list(group))


def is_table(thing: Line | MarkdownTable) -> bool:
    return isinstance(thing, MarkdownTable)


def write_page(page: fitz.Page, levels: dict[int, int]) -> str:
    tables, written = find_tables(page), set()
    parts: list[str] = []

    def add(text: str) -> None:
        # the points of a list are often blocks of their own
        apart = not (parts and is_list(parts[-1]) and is_list(text))
        parts.append(('\n' if parts and apart else '') + text)

    for block in page.get_text('dict', flags=FLAGS)['blocks']:
        for table_next, group in groupby(
            read_lines(block, tables), lambda x: type(x) is MarkdownTable
        ):
            if not table_next:
                for text in write_block(list(group), levels):
                    add(text)
                continue
            for table in group:
                if table.box not in written:
                    written.add(table.box)
                    add(write_table(table.rows))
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
            levels = find_levels(doc, wanted)
            for done, number in enumerate(wanted, 1):
                texts[number] = write_page(doc[number - 1], levels)
                if progress:
                    progress(done, len(wanted))
    except ValueError:
        raise
    except Exception:
        raise damaged(name)
    with open(output, 'w', encoding='utf-8') as f:
        f.write('\n\n'.join(text for text in texts.values() if text) + '\n')
    return texts
