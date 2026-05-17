from collections.abc import Iterator
from typing import NamedTuple

import fitz
import pikepdf

from paperkit.checks.pdfa import Problem, run_verapdf
from paperkit.tools.common import damaged, open_pdf
from paperkit.tools.fill import full_name, widgets
from paperkit.tools.hidden import BROKEN

LONG = 20
MOST_PAGES = 50
DEEPEST = 100
# what programs write when nobody typed a title
NO_TITLES = ('untitled', '(anonymous)', 'anonymous')


class Finding(NamedTuple):
    good: bool
    title: str
    text: str
    pages: list[int] = []


class Report(NamedTuple):
    findings: list[Finding]
    program: str = ''
    rules: int = 0
    broken: int = 0
    problems: list[Problem] = []


class Part(NamedTuple):
    """One thing in the structure of the document, like a heading or a picture."""

    kind: str
    thing: pikepdf.Object
    page: int | None


def read_parts(pdf: pikepdf.Pdf) -> Iterator[Part]:
    """Walks over the tags in reading order."""
    numbers = {page.objgen: number for number, page in enumerate(pdf.pages, 1)}
    names = pdf.Root.StructTreeRoot.get('/RoleMap', {})
    seen = set()
    todo = [(pdf.Root.StructTreeRoot, None, 0)]
    while todo:
        thing, page, depth = todo.pop()
        if isinstance(thing, pikepdf.Array):
            todo += [(child, page, depth) for child in reversed(list(thing))]
            continue
        if not isinstance(thing, pikepdf.Dictionary) or depth > DEEPEST:
            continue
        if thing.is_indirect:
            if thing.objgen in seen:
                continue
            seen.add(thing.objgen)
        if '/Pg' in thing:
            page = numbers.get(thing.Pg.objgen)
        if '/S' in thing:
            kind = str(thing.S)
            # programs can have own names for the normal kinds
            for _ in range(5):
                kind = str(names.get(kind, kind))
            yield Part(kind[1:], thing, page)
        if '/K' in thing:
            todo.append((thing.K, page, depth + 1))


def pages_of(parts: list[Part]) -> list[int]:
    return sorted({part.page for part in parts if part.page})[:MOST_PAGES]


def has_words(value: pikepdf.Object | None) -> bool:
    return value is not None and bool(str(value).strip())


def check_start(pdf: pikepdf.Pdf) -> Iterator[Finding]:
    words = pdf.open_metadata().get('dc:title') or pdf.docinfo.get('/Title')
    title = has_words(words) and str(words).lower() not in NO_TITLES
    shown = bool(pdf.Root.get('/ViewerPreferences', {}).get('/DisplayDocTitle', False))
    yield Finding(
        title and shown,
        'Title',
        'The file has a title and shows it in the window.'
        if title and shown
        else 'There is a title, but the window shows the file name.'
        if title
        else 'There is no title. A screen reader says only the file name.',
    )
    language = str(pdf.Root.get('/Lang', '')).strip()
    yield Finding(
        bool(language),
        'Language',
        f'The language is set to "{language[:20]}".'
        if language
        else 'The language is not set, so a screen reader can read it with the wrong voice.',
    )
    if len(pdf.pages) > LONG:
        marks = '/Outlines' in pdf.Root and '/First' in pdf.Root.Outlines
        yield Finding(
            marks,
            'Bookmarks',
            'There are bookmarks.' if marks else f'{len(pdf.pages)} pages and no bookmarks.',
        )


def check_text(name: str) -> Finding:
    with fitz.open(name) as doc:
        empty = [
            number
            for number, page in enumerate(doc, 1)
            if not page.get_text().strip() and (page.get_images() or page.get_drawings())
        ]
    return Finding(
        not empty,
        'Text',
        'Every page has real text.'
        if not empty
        else 'These pages are only pictures, nobody can listen to them. Use ocr.',
        empty[:MOST_PAGES],
    )


def check_tags(pdf: pikepdf.Pdf) -> Iterator[Finding]:
    tagged = '/StructTreeRoot' in pdf.Root and bool(pdf.Root.get('/MarkInfo', {}).get('/Marked'))
    parts = list(read_parts(pdf)) if tagged else []
    if not parts:
        yield Finding(
            False,
            'Structure',
            'There are no tags, so a screen reader does not know what is a heading, a list or a '
            'table, and in which order to read. Pictures and headings can not be checked. This is '
            'best done in the program that made the file, export it as "tagged pdf".',
        )
        return
    yield Finding(True, 'Structure', f'The file has tags for {len(parts)} parts of the text.')
    pictures = [part for part in parts if part.kind == 'Figure']
    if pictures:
        silent = [
            part
            for part in pictures
            if not has_words(part.thing.get('/Alt'))
            and not has_words(part.thing.get('/ActualText'))
        ]
        yield Finding(
            not silent,
            'Pictures',
            f'{len(silent)} of {len(pictures)} pictures have no text that says what they show.'
            if silent
            else 'Every picture has a text. Read if it says what the picture shows.',
            pages_of(silent),
        )
    yield from check_headings(parts)
    tables = [part for part in parts if part.kind == 'Table']
    if tables:
        without = [part for part in tables if not has_header(part.thing)]
        yield Finding(
            not without,
            'Tables',
            f'{len(without)} of {len(tables)} tables have no head cells.'
            if without
            else 'Every table has head cells.',
            pages_of(without),
        )


def check_headings(parts: list[Part]) -> Iterator[Finding]:
    headings = [part for part in parts if part.kind in ('H', *(f'H{i}' for i in range(1, 7)))]
    if not headings:
        yield Finding(False, 'Headings', 'There are no headings to jump from one to the next.')
        return
    jumps, before = [], 0
    for part in headings:
        level = int(part.kind[1:] or 1)
        if level > before + 1:
            jumps.append(part)
        before = level
    yield Finding(
        not jumps,
        'Headings',
        'The headings jump over a level, like from 1 to 3.'
        if jumps
        else 'There are headings and they do not jump over a level.',
        pages_of(jumps),
    )


def has_header(table: pikepdf.Object) -> bool:
    todo, count = [table], 0
    while todo and count < 5000:
        thing = todo.pop()
        count += 1
        if isinstance(thing, pikepdf.Array):
            todo += list(thing)
        elif isinstance(thing, pikepdf.Dictionary):
            if thing.get('/S') == '/TH':
                return True
            if '/K' in thing:
                todo.append(thing.K)
    return False


def check_fields(pdf: pikepdf.Pdf) -> Iterator[Finding]:
    fields = {}
    for widget in widgets(pdf):
        parent, text = widget, None
        for _ in range(10):
            text = text or parent.get('/TU')
            if '/Parent' not in parent:
                break
            parent = parent.Parent
        fields[full_name(widget)] = has_words(text)
    if fields:
        silent = [name for name, good in fields.items() if not good]
        yield Finding(
            not silent,
            'Form fields',
            f'{len(silent)} of {len(fields)} fields have no label for a screen reader.'
            if silent
            else 'Every field has a label.',
        )


def check_accessibility(name: str) -> Report:
    open_pdf(name)
    try:
        with pikepdf.open(name) as pdf:
            findings = [
                *check_start(pdf),
                check_text(name),
                *check_tags(pdf),
                *check_fields(pdf),
            ]
    except BROKEN + (RuntimeError,):
        raise damaged(name)
    report = run_verapdf(name, 'ua1')
    if report is None:
        return Report(findings)
    return Report(findings, report.program, report.rules, report.failed, report.problems)


def write_findings(report: Report, output: str) -> None:
    with open(output, 'w', encoding='utf-8') as f:
        for finding in sorted(report.findings, key=lambda finding: finding.good):
            f.write(f'{"good" if finding.good else "BAD "} {finding.title}: {finding.text}')
            f.write(f' Pages {", ".join(map(str, finding.pages))}.\n' if finding.pages else '\n')
        if report.program:
            f.write(
                f'\n{report.program}: {report.broken} of {report.rules} rules of PDF/UA-1 broken.\n'
            )
        f.write('\nThis is only what a program can see. Try the file with a screen reader too.\n')
