import re
from typing import NamedTuple

import fitz
import pikepdf

from paperkit.tools.common import check_output, damaged, open_pdf
from paperkit.tools.hidden import BROKEN

LONGEST = 200
# what programs write when nobody typed a title
NO_TITLES = ('untitled', '(anonymous)', 'anonymous')
# short words that only this language has, or much more than the others
WORDS = {
    'en': 'the and of to is with for this not are'.split(),
    'de': 'der die und das ist mit nicht auf eine für'.split(),
    'fr': 'le les et des est une pour dans vous sur'.split(),
    'es': 'el los y que una para por con las del'.split(),
    'it': 'il di che è per una con non della sono'.split(),
    'nl': 'het een van niet voor zijn op met ook wordt'.split(),
}


class Names(NamedTuple):
    title: str
    language: str


def read_names(pdf: pikepdf.Pdf) -> Names:
    title = pdf.open_metadata().get('dc:title') or pdf.docinfo.get('/Title') or ''
    title = ' '.join(str(title).split())
    language = str(pdf.Root.get('/Lang', '')).strip()
    return Names('' if title.lower() in NO_TITLES else title, language)


def guess_title(doc: fitz.Document) -> str:
    """The biggest text on the first page."""
    lines = [
        (round(max(span['size'] for span in line['spans']), 1), line)
        for block in doc[0].get_text('dict', flags=fitz.TEXTFLAGS_TEXT)['blocks']
        for line in block['lines']
        if any(span['text'].strip() for span in line['spans'])
    ]
    # without a bigger text there is no title
    if len({size for size, _ in lines}) < 2:
        return ''
    biggest = max(size for size, _ in lines)
    words = [span['text'] for size, line in lines[:30] if size == biggest for span in line['spans']]
    text = ' '.join(' '.join(words).split())
    return text if len(text) <= 120 else ''


def guess_language(doc: fitz.Document) -> str:
    words = []
    for page in doc.pages(0, min(5, len(doc))):
        words += re.findall(r'[^\W\d_]+', page.get_text().lower())
    counts = {language: sum(map(words.count, some)) for language, some in WORDS.items()}
    best, second = sorted(counts, key=lambda language: -counts[language])[:2]
    return best if counts[best] >= 5 and counts[best] > 1.3 * counts[second] else ''


def look_at_names(name: str) -> dict[str, dict[str, str]]:
    """What the file says now, and a guess for what is missing."""
    open_pdf(name)
    try:
        with pikepdf.open(name) as pdf:
            now = read_names(pdf)
        with fitz.open(name) as doc:
            guess = Names(guess_title(doc), guess_language(doc))
    except BROKEN + (RuntimeError,):
        raise damaged(name)
    return {'now': now._asdict(), 'guess': guess._asdict()}


def set_names(name: str, output: str, title: str = '', language: str = '') -> None:
    """An empty value keeps what is in the file."""
    title = ' '.join(title.split())[:LONGEST]
    if not title and not language:
        raise ValueError('type a title or choose a language')
    check_output([name], output)
    open_pdf(name)
    try:
        with pikepdf.open(name) as pdf:
            if any(
                '/ByteRange' in thing
                for thing in pdf.objects
                if isinstance(thing, pikepdf.Dictionary)
            ):
                raise ValueError('this file is signed, a change would break the signature')
            if title:
                with pdf.open_metadata(set_pikepdf_as_editor=False) as about:
                    about['dc:title'] = title
                pdf.docinfo.Title = title
            if read_names(pdf).title:
                # without this the window shows the file name
                if '/ViewerPreferences' not in pdf.Root:
                    pdf.Root.ViewerPreferences = pikepdf.Dictionary()
                pdf.Root.ViewerPreferences.DisplayDocTitle = True
            if language:
                pdf.Root.Lang = pikepdf.String(language)
            pdf.save(output, fix_metadata_version=False)
    except ValueError:
        raise
    except BROKEN:
        raise damaged(name)
