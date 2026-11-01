"""Reads real scans with tesseract and with the vision model and counts the wrong words.

python -m eval.scans FOLDER    the pictures are downloaded into the folder once
"""

import argparse
import json
import os
import re
import tempfile
import time
import unicodedata
import urllib.request
from collections import Counter, defaultdict

import fitz

from paperkit import settings, tools
from paperkit.ask.scan import read_scan

HERE = os.path.dirname(__file__)
LANGUAGES = {'en': 'eng', 'de': 'frk', 'fr': 'fra'}


def get_picture(page: dict, folder: str) -> str:
    path = os.path.join(folder, f'{page["id"]}.jpg')
    if not os.path.exists(path):
        request = urllib.request.Request(page['picture'], headers={'User-Agent': 'paperkit-eval'})
        with urllib.request.urlopen(request, timeout=60) as r:
            data = r.read()
        with open(path, 'wb') as f:
            f.write(data)
    return path


def make_scan(picture: str, path: str) -> None:
    with fitz.open() as doc, fitz.open(picture) as image:
        wide, high = image[0].rect.width, image[0].rect.height
        # like a page of 8 inches
        sheet = doc.new_page(width=576, height=576 * high / wide)
        sheet.insert_image(sheet.rect, filename=picture)
        doc.save(path)


def read_text(path: str) -> str:
    with fitz.open(path) as doc:
        return '\n'.join(page.get_text() for page in doc)


def split_words(text: str) -> list[str]:
    text = unicodedata.normalize('NFKC', text.replace('\xad', '')).replace('ſ', 's').lower()
    text = re.sub(r'(\w)[-⸗¬]\s*\n\s*(\w)', r'\1\2', text)
    return re.findall(r'\w+', text)


def count_wrong(right: list[str], read: list[str]) -> int:
    """How many words must be changed, added or removed."""
    row = list(range(len(read) + 1))
    for i, word in enumerate(right, 1):
        before, row[0] = row[0], i
        for j, other in enumerate(read, 1):
            before, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, before + (word != other))
    return row[-1]


def count_found(right: list[str], read: list[str]) -> int:
    """The same without the order, columns can be read in another one."""
    return (Counter(right) & Counter(read)).total()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('folder')
    folder = parser.parse_args().folder
    with open(os.path.join(HERE, 'scans.json'), encoding='utf-8') as f:
        pages = json.load(f)
    totals = defaultdict(Counter)
    with tempfile.TemporaryDirectory() as temp:
        scan, output = os.path.join(temp, 'scan.pdf'), os.path.join(temp, 'out.pdf')
        for page in pages:
            make_scan(get_picture(page, folder), scan)
            right = split_words(page['text'])
            language = LANGUAGES[page['language']]
            line = [f'{page["id"]:>3} {page["kind"]:12} {len(right):5} words']
            for name, read in (
                ('tesseract', lambda: tools.ocr(scan, output, language)),
                (settings.VISION_MODEL, lambda: read_scan(scan, output)),
            ):
                start = time.monotonic()
                try:
                    read()
                    words = split_words(read_text(output))
                except ValueError as e:
                    # a page that is refused counts as a page without words
                    print(f'{name} refused {page["id"]}: {e}')
                    words = []
                counts = Counter(
                    words=len(right),
                    wrong=count_wrong(right, words),
                    found=count_found(right, words),
                    seconds=time.monotonic() - start,
                    pages=1,
                )
                line.append(f'{name} {counts["wrong"]} wrong {counts["found"]} found')
                for kind in (page['kind'], 'all'):
                    totals[kind, name] += counts
            print(', '.join(line), flush=True)
    for (kind, name), c in sorted(totals.items()):
        print(
            f'{kind:12} {name:20} {c["pages"]:3} pages {c["words"]:6} words, '
            f'{c["wrong"] / c["words"]:.1%} wrong, {c["found"] / c["words"]:.1%} found, '
            f'{c["seconds"] / c["pages"]:.1f} s a page'
        )


if __name__ == '__main__':
    main()
