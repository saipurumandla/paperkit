import re
from collections.abc import Iterator
from typing import BinaryIO, NamedTuple

import pdfplumber
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from pdfplumber.page import Page
from pdfplumber.utils import cluster_objects

from paperkit.tools.common import Progress, damaged, open_pdf, parse_pages
from paperkit.tools.word import has_text

# 1,234.50 and 1.234,50 and 1234.5, but not 007
ENGLISH = re.compile(r'-?([1-9]\d{0,2}(,\d{3})+|0|[1-9]\d*)(\.\d{1,2})?')
GERMAN = re.compile(r'-?([1-9]\d{0,2}(\.\d{3})+|0|[1-9]\d*)(,\d{1,2})')
# a thousand in one country and a bit more than one in the other
UNCLEAR = re.compile(r'-?\d{1,3}[.,]\d{3}')
MOST_DIGITS = 15
# space between two columns, in heights of the letters
COLUMN_GAP = 1.0
# more than this between two lines and it is another table
LINE_GAP = 3.0


class Table(NamedTuple):
    page: int
    rows: list[list[str]]

    def number_columns(self) -> list[bool]:
        """Columns that are easier to read when they end at the same place."""
        answer = []
        for texts in zip(*self.rows[1:]):
            used = [text for text in texts if text]
            numbers = [
                text
                for text in used
                if re.search(r'\d', text) and not re.search(r'[^\W\d_]{2}', text)
            ]
            answer.append(len(numbers) * 2 > len(used))
        return answer


def to_number(text: str) -> str | int | float:
    if UNCLEAR.fullmatch(text):
        return text
    if ENGLISH.fullmatch(text):
        plain = text.replace(',', '')
    elif GERMAN.fullmatch(text):
        plain = text.replace('.', '').replace(',', '.')
    else:
        return text
    # excel rounds longer numbers, an account number would change
    if len(plain) > MOST_DIGITS:
        return text
    return float(plain) if '.' in plain else int(plain)


def clean(rows: list[list[str | None]]) -> list[list[str]]:
    texts = [
        [' '.join(ILLEGAL_CHARACTERS_RE.sub('', cell or '').split()) for cell in row]
        for row in rows
    ]
    texts = [row for row in texts if any(row)]
    used = [any(column) for column in zip(*texts)]
    return [[cell for cell, keep in zip(row, used) if keep] for row in texts]


def read_parts(page: Page) -> Iterator[list[dict]]:
    """Every line of the page, cut where the space is wide. Words are never cut."""
    for words in cluster_objects(page.extract_words(), 'top', 3):
        line: list[dict] = []
        for word in sorted(words, key=lambda word: word['x0']):
            height = word['bottom'] - word['top']
            if line and word['x0'] - line[-1]['x1'] < COLUMN_GAP * height:
                line[-1].update(x1=word['x1'], text=f'{line[-1]["text"]} {word["text"]}')
            else:
                line.append(dict(word))
        yield line


def put_in_columns(lines: list[list[dict]]) -> list[list[str]]:
    columns: list[list[float]] = []
    for part in sorted((part for line in lines for part in line), key=lambda part: part['x0']):
        if columns and part['x0'] < columns[-1][1]:
            columns[-1][1] = max(columns[-1][1], part['x1'])
        else:
            columns.append([part['x0'], part['x1']])
    return [
        [
            ' '.join(part['text'] for part in line if left <= part['x0'] < right)
            for left, right in columns
        ]
        for line in lines
    ]


def tables_by_gaps(page: Page) -> Iterator[list[list[str]]]:
    found: list[list[dict]] = []
    for line in read_parts(page):
        far = found and line[0]['top'] - found[-1][0]['bottom'] > LINE_GAP * (
            line[0]['bottom'] - line[0]['top']
        )
        if len(line) < 2 or far:
            yield put_in_columns(found)
            found = []
        if len(line) > 1:
            found.append(line)
    yield put_in_columns(found)


def find_tables(
    name: str, borders: str = 'lines', pages: str | None = None, progress: Progress | None = None
) -> list[Table]:
    total = len(open_pdf(name).pages)
    wanted = sorted(parse_pages(pages, total)) if pages else range(1, total + 1)
    tables = []
    try:
        if not has_text(name):
            raise ValueError('there is no text in this file, use ocr first')
        with pdfplumber.open(name) as pdf:
            for done, number in enumerate(wanted, 1):
                page = pdf.pages[number - 1]
                found = page.extract_tables() if borders == 'lines' else tables_by_gaps(page)
                for rows in found:
                    table = Table(number, clean(rows))
                    # one column is a box around text
                    if len(table.rows) > 1 and len(table.rows[0]) > 1:
                        tables.append(table)
                page.flush_cache()
                if progress:
                    progress(done, len(wanted))
    except ValueError:
        raise
    except Exception:
        raise damaged(name)
    if not tables:
        raise ValueError(
            'found no table' + (' with lines, try it without lines' if borders == 'lines' else '')
        )
    return tables


def save_tables(tables: list[Table], output: str | BinaryIO) -> None:
    book = Workbook()
    book.remove(book.active)
    for number, table in enumerate(tables, 1):
        sheet = book.create_sheet(f'{number}, page {table.page}')
        for row, texts in enumerate(table.rows, 1):
            for column, text in enumerate(texts, 1):
                cell = sheet.cell(row, column)
                cell.value = to_number(text)
                if cell.data_type == 'f':
                    # text from a stranger must not become a formula
                    cell.data_type = 's'
        for column, texts in enumerate(zip(*table.rows), 1):
            width = max(len(text) for text in texts)
            sheet.column_dimensions[get_column_letter(column)].width = min(width + 3, 60)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
    book.save(output)
