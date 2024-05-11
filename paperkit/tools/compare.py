import os
import re
import subprocess
import tempfile
from collections.abc import Iterator
from typing import NamedTuple

import fitz

from paperkit import settings
from paperkit.tools.common import damaged, open_pdf

# words that stay the same, before and after a change
AROUND = 8
BLOCK = re.compile(r'^(\d+)(?:,(\d+))?([acd])(\d+)(?:,(\d+))?$', re.MULTILINE)


class Word(NamedTuple):
    text: str
    page: int


class Change(NamedTuple):
    old_page: int
    new_page: int
    # kind and text, kind is same, old or new
    parts: list[tuple[str, str]]


class Block(NamedTuple):
    old: slice
    new: slice


def read_words(name: str) -> list[Word]:
    open_pdf(name)
    flags = fitz.TEXTFLAGS_WORDS & ~fitz.TEXT_PRESERVE_LIGATURES
    try:
        with fitz.open(name) as doc:
            words = [
                Word(word[4], page.number + 1)
                for page in doc
                for word in page.get_text('words', flags=flags)
            ]
    except Exception:
        raise damaged(name)
    if not words:
        raise ValueError(f'there is no text in {os.path.basename(name)}, use ocr first')
    return words


def find_blocks(old: list[Word], new: list[Word]) -> Iterator[Block]:
    """The diff program is much faster than difflib on a long contract."""
    with tempfile.TemporaryDirectory() as folder:
        paths = [os.path.join(folder, name) for name in ('old', 'new')]
        for path, words in zip(paths, (old, new)):
            with open(path, 'w', encoding='utf-8', errors='replace', newline='\n') as f:
                f.writelines(f'{word.text}\n' for word in words)
        try:
            answer = subprocess.run(
                ['diff', '--text', *paths],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=settings.PROGRAM_SECONDS,
            )
        except subprocess.TimeoutExpired:
            raise ValueError('these files take too long, compare smaller ones')
    for match in BLOCK.finditer(answer.stdout.decode('utf-8', 'replace')):
        old_start, old_end, kind, new_start, new_end = match.groups()
        # for a and d one side is only the line before
        yield Block(
            slice(int(old_start) - (kind != 'a'), int(old_end or old_start)),
            slice(int(new_start) - (kind != 'd'), int(new_end or new_start)),
        )


def join(words: list[Word]) -> str:
    return ' '.join(word.text for word in words)


def compare_text(old_name: str, new_name: str) -> list[Change]:
    old, new = read_words(old_name), read_words(new_name)
    changes: list[Change] = []
    end = 0
    for block in find_blocks(old, new):
        between = block.new.start - end
        if changes and between <= 2 * AROUND:
            parts = changes[-1].parts
            parts[-1] = ('same', join(new[end : block.new.start]))
        else:
            parts = [('same', join(new[max(0, block.new.start - AROUND) : block.new.start]))]
            changes.append(
                Change(
                    old[min(block.old.start, len(old) - 1)].page,
                    new[min(block.new.start, len(new) - 1)].page,
                    parts,
                )
            )
        end = block.new.stop
        parts += [
            ('old', join(old[block.old])),
            ('new', join(new[block.new])),
            ('same', join(new[end : end + AROUND])),
        ]
    return [change._replace(parts=[part for part in change.parts if part[1]]) for change in changes]


def write_changes(changes: list[Change], output: str) -> None:
    signs = {'same': '{}', 'old': '[-{}-]', 'new': '{{+{}+}}'}
    with open(output, 'w', encoding='utf-8') as f:
        f.write('[-removed-] {+added+}\n')
        for change in changes:
            text = ' '.join(signs[kind].format(text) for kind, text in change.parts)
            f.write(f'\npage {change.old_page}, new page {change.new_page}\n{text}\n')
