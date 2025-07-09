import glob
import os
import re
import subprocess
import sys
from collections import OrderedDict
from functools import lru_cache

from paperkit.tools.common import NothingToDo, Progress, check_output, open_pdf, run_program

LANGUAGES = {
    'ara': 'Arabic',
    'chi_sim': 'Chinese, simplified',
    'chi_tra': 'Chinese, traditional',
    'ces': 'Czech',
    'dan': 'Danish',
    'deu': 'German',
    'ell': 'Greek',
    'eng': 'English',
    'fin': 'Finnish',
    'fra': 'French',
    'hin': 'Hindi',
    'hun': 'Hungarian',
    'ita': 'Italian',
    'jpn': 'Japanese',
    'kor': 'Korean',
    'nld': 'Dutch',
    'nor': 'Norwegian',
    'pol': 'Polish',
    'por': 'Portuguese',
    'rus': 'Russian',
    'spa': 'Spanish',
    'swe': 'Swedish',
    'tur': 'Turkish',
    'ukr': 'Ukrainian',
}
# with -m it does not start on python 3.13.4 and newer
START = 'import sys; from ocrmypdf.__main__ import run; sys.exit(run())'
ERRORS = {3: 'ocr is not installed correctly on this server'}


@lru_cache
def ocr_languages() -> dict[str, str]:
    """Code -> name of every language that tesseract can read here."""
    try:
        # old tesseract prints the list to stderr
        text = subprocess.check_output(
            ['tesseract', '--list-langs'], stderr=subprocess.STDOUT, timeout=10
        )
    except (OSError, subprocess.SubprocessError):
        return {}
    codes = [
        line
        for line in text.decode('utf-8', 'replace').splitlines()
        if re.match(r'[a-z]{3}(_\w+)?$', line) and line not in ('osd', 'equ')
    ]
    languages = {code: LANGUAGES.get(code, code) for code in codes}
    return OrderedDict(sorted(languages.items(), key=lambda item: item[1]))


def count_skipped(text: str) -> int:
    found = re.findall(r'\[OCR skipped on page\(s\) (\d+)(?:-(\d+))?\]', text)
    return sum(int(last or first) - int(first) + 1 for first, last in found)


def ocr(name: str, output: str, language: str = 'eng', progress: Progress | None = None) -> None:
    """Put invisible text behind the scanned pages."""
    check_output([name], output)
    if not ocr_languages():
        raise ValueError('tesseract is not installed on this server')
    if language not in ocr_languages():
        raise ValueError(f'this server cant read the language {language}')
    pages = len(open_pdf(name).pages)
    folder = os.path.dirname(os.path.abspath(name))
    text_file = output + '.txt'

    def watch(text: str) -> None:
        # ocrmypdf prints nothing useful, but it leaves one of these for every scanned page
        ready = glob.glob(os.path.join(glob.escape(folder), '*', '0*_ocr_tess.txt'))
        if progress:
            progress(min(len(ready), pages), pages)

    run_program(
        [
            sys.executable,
            '-c',
            START,
            '--output-type',
            'pdf',
            '--quiet',
            '--skip-big',
            '100',
            '--skip-text',
            '--sidecar',
            text_file,
            '-l',
            language,
            name,
            output,
        ],
        name,
        watch,
        errors=ERRORS,
    )
    with open(text_file, encoding='utf-8') as f:
        skipped = count_skipped(f.read())
    os.remove(text_file)
    if skipped == pages:
        os.remove(output)
        raise NothingToDo('found no scanned page without text in this file')
