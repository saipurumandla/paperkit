import os

from paperkit.tools.common import (
    NothingToDo,
    Progress,
    check_output,
    damaged,
    open_pdf,
    run_program,
)

LEVELS = {'light': '/printer', 'normal': '/ebook', 'strong': '/screen'}


def compress(
    name: str, output: str, level: str = 'normal', progress: Progress | None = None
) -> None:
    if level not in LEVELS:
        raise ValueError('level must be light, normal or strong')
    check_output([name], output)
    pages = len(open_pdf(name).pages)
    with open(name, 'rb') as f:
        # ghostscript runs anything else as a postscript program
        if f.read(5) != b'%PDF-':
            raise damaged(name)

    def watch(text: str) -> None:
        if progress:
            progress(text.count('\nPage '), pages)

    run_program(
        [
            'gs',
            '-dSAFER',
            '-dBATCH',
            '-dNOPAUSE',
            '-sDEVICE=pdfwrite',
            '-dPDFSETTINGS=' + LEVELS[level],
            '-sOutputFile=' + output,
            name,
        ],
        name,
        watch,
    )
    if len(open_pdf(output).pages) != pages:
        raise damaged(name)
    if os.path.getsize(output) >= os.path.getsize(name):
        raise NothingToDo(f'{os.path.basename(name)} does not get smaller with this')
