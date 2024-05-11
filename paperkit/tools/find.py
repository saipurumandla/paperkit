import re
from collections.abc import Iterator

import fitz

from paperkit.tools.common import damaged, open_pdf

MM = 25.4 / 72
# a bit more than the letters, in points
EDGE = 0.7
MOST = 2000
# page, left, top, width, height in mm
Place = tuple[int, float, float, float, float]


def is_card(text: str) -> bool:
    digits = [int(c) for c in text if c.isdigit()]
    doubled = [sum(divmod(2 * d, 10)) for d in digits[-2::-2]]
    return len(set(digits)) > 1 and (sum(digits[-1::-2]) + sum(doubled)) % 10 == 0


def is_iban(text: str) -> bool:
    text = re.sub(r'\W', '', text).upper()
    numbers = ''.join(str(int(c, 36)) for c in text[4:] + text[:4])
    return 15 <= len(text) <= 34 and int(numbers) % 97 == 1


def is_phone(text: str) -> bool:
    return 7 <= sum(c.isdigit() for c in text) <= 15


PATTERNS = {
    'email': (re.compile(r'[\w.+-]{1,64}@(?:[\w-]{1,63}\.){1,8}[^\W\d_]{2,24}'), None),
    # a date like 03.04.2022 starts with 0 too
    'phone': (
        re.compile(
            r'(?<![\w.,-])(?!\d\d?([./-])\d\d?\1\d{2,4}\b)'
            r'(?:\+|\(?0)\d?(?:[ ()/.-]{0,3}\d){5,14}(?![\w-])'
        ),
        is_phone,
    ),
    'iban': (re.compile(r'\b[A-Za-z]{2}\d{2}(?: ?[A-Za-z0-9]){11,30}\b'), is_iban),
    'card': (re.compile(r'(?<![\w-])\d(?:[ -]?\d){12,18}(?![\w-])'), is_card),
}


def find_iban(text: str) -> Iterator[tuple[int, int]]:
    # words after the number look like a part of it, so try shorter ones too
    for match in PATTERNS['iban'][0].finditer(text):
        for end in range(match.end(), match.start() + 14, -1):
            whole = text[end - 1].isalnum() and not text[end : end + 1].isalnum()
            if whole and is_iban(text[match.start() : end]):
                yield match.start(), end
                break


def find_in(text: str, kind: str, words: str) -> Iterator[tuple[int, int]]:
    if kind == 'iban':
        yield from find_iban(text)
        return
    if kind == 'text':
        parts = [re.escape(word) for word in words.split()]
        pattern, check = re.compile(r'\s+'.join(parts), re.IGNORECASE), None
    else:
        pattern, check = PATTERNS[kind]
    for match in pattern.finditer(text):
        if check is None or check(match.group()):
            yield match.span()


def read_letters(page: fitz.Page) -> tuple[str, list]:
    """Text of the page with the place of every letter, None where a line ends."""
    letters, places = [], []
    for block in page.get_text('rawdict', flags=fitz.TEXT_PRESERVE_WHITESPACE)['blocks']:
        for line in block['lines']:
            for span in line['spans']:
                for letter in span['chars']:
                    letters.append(letter['c'][:1] or ' ')
                    places.append(letter['bbox'])
            letters.append('\n')
            places.append(None)
    return ''.join(letters), places


def boxes_around(places: list, turn: fitz.Matrix) -> Iterator[tuple[float, float, float, float]]:
    area = None
    for place in places + [None]:
        if place is not None:
            area = fitz.Rect(place) if area is None else area | fitz.Rect(place)
        elif area is not None:
            area = (area * turn).normalize() + (-EDGE, 0, EDGE, 0)
            yield area.x0 * MM, area.y0 * MM, area.width * MM, area.height * MM
            area = None


def find_text(name: str, kind: str, words: str = '') -> list[Place]:
    """Places of email, phone, iban or card numbers, or of the given words."""
    if kind not in PATTERNS and kind != 'text':
        raise ValueError('can look for email, phone, iban, card or text')
    if kind == 'text' and len(''.join(words.split())) < 2:
        raise ValueError('type at least 2 letters to look for')
    open_pdf(name)
    found: list[Place] = []
    has_text = False
    try:
        with fitz.open(name) as doc:
            for number, page in enumerate(doc, 1):
                text, places = read_letters(page)
                has_text = has_text or bool(text.strip())
                for start, end in find_in(text, kind, words):
                    for box in boxes_around(places[start:end], page.rotation_matrix):
                        found.append((number, *(round(value, 2) for value in box)))
                if len(found) > MOST:
                    raise ValueError(f'more than {MOST} places, look for something longer')
    except RuntimeError:
        raise damaged(name)
    if not has_text:
        raise ValueError('there is no text in this file, use ocr first')
    return found
