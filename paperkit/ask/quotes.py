import re
from difflib import SequenceMatcher

import fitz

from paperkit.ask.text import Page

# a model often changes a comma or leaves out a word when it copies
LEAST_PART = 0.6
LEAST_LETTERS = 6
# left, top, width and height, as a part of the page
Box = tuple[float, float, float, float]


def words_of(text: str) -> list[str]:
    return re.findall(r'\w+', text.casefold())


def matching_words(quote: str, text: str) -> list[str]:
    """The longest part of the quote that really is in the text."""
    wanted, there = words_of(quote), words_of(text)
    match = SequenceMatcher(None, wanted, there, autojunk=False).find_longest_match()
    found = wanted[match.a : match.a + match.size]
    if match.size < LEAST_PART * len(wanted) or len(''.join(found)) < LEAST_LETTERS:
        return []
    return found


def find_quote(quote: str, page: int, pages: list[Page]) -> tuple[int, list[str]] | None:
    """Page and words of a quote. The model can be wrong with the page, so all are tried."""
    for other in sorted(pages, key=lambda other: other.number != page):
        words = matching_words(quote, other.text)
        if words:
            return other.number, words
    return None


def mark_words(name: str, page: int, words: list[str]) -> list[Box]:
    """Where these words are on the page, one box for every line."""
    with fitz.open(name) as doc:
        sheet = doc[page - 1]
        found = [(one[:4], part) for one in sheet.get_text('words') for part in words_of(one[4])]
        size = len(words)
        for start in range(len(found) - size + 1):
            if [part for _, part in found[start : start + size]] == words:
                break
        else:
            return []
        lines: list[fitz.Rect] = []
        for place, _ in found[start : start + size]:
            place = fitz.Rect(place) * sheet.rotation_matrix
            if lines and abs(lines[-1].y0 - place.y0) < place.height / 2:
                lines[-1] |= place
            else:
                lines.append(place)
        wide, high = sheet.rect.width, sheet.rect.height
        return [
            (line.x0 / wide, line.y0 / high, line.width / wide, line.height / high)
            for line in lines
        ]
