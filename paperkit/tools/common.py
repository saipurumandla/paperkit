import os
import signal
import subprocess
import tempfile
import time
from contextlib import contextmanager
from typing import Callable, Container, Dict, Iterator, List, Optional, Set, Union

from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter

from paperkit import settings

# how many pages are done, and all pages
Progress = Callable[[int, int], None]


def parse_pages(text: str, total: int) -> Set[int]:
    """Turn '1,4-6' into {1, 4, 5, 6}."""
    pages: Set[int] = set()
    for part in text.split(','):
        start, dash, end = part.partition('-')
        try:
            first = int(start)
            last = int(end) if dash else first
        except ValueError:
            raise ValueError(f'cant read pages "{text}", use for example 1,4-6')
        if first > last:
            raise ValueError(f'"{part.strip()}" is backwards')
        if first < 1 or last > total:
            raise ValueError(f'no page {part.strip()}, the file has {total}')
        pages.update(range(first, last + 1))
    return pages


def damaged(name: str) -> ValueError:
    return ValueError(f'cant read {os.path.basename(name)}, the file is damaged')


def check_header(name: str) -> None:
    with open(name, 'rb') as f:
        if b'%PDF-' not in f.read(1024):
            raise ValueError(f'{os.path.basename(name)} is not a pdf file')


def open_pdf(name: str) -> PdfFileReader:
    check_header(name)
    try:
        reader = PdfFileReader(name, strict=False)
        if not reader.isEncrypted:
            reader.getPage(0)
    except Exception:
        # pypdf2 can raise KeyError or TypeError too on a broken file
        raise damaged(name)
    if reader.isEncrypted:
        raise ValueError(f'{os.path.basename(name)} has a password')
    return reader


def check_output(inputs: List[str], output: str) -> None:
    if os.path.exists(output) and any(os.path.samefile(name, output) for name in inputs):
        raise ValueError(f'{output} is an input file, pick another name')


def save(writer: Union[PdfFileWriter, PdfFileMerger], output: str) -> None:
    try:
        with open(output, 'wb') as f:
            writer.write(f)
    except OSError:
        raise
    except Exception:
        os.remove(output)
        raise ValueError('cant save the result, a page is damaged')


@contextmanager
def only_pages(reader: PdfFileReader, wanted: Container[int]) -> Iterator[None]:
    """A link would take its page along, so the other pages are empty while we save."""
    emptied = []
    for number, page in enumerate(reader.pages, 1):
        if number not in wanted and page.indirectRef:
            real = page.indirectRef.getObject()
            emptied.append((real, dict(real)))
            real.clear()
    try:
        yield
    finally:
        for real, old in emptied:
            real.update(old)


def is_finished(process: subprocess.Popen) -> bool:
    try:
        process.wait(0.2)
    except subprocess.TimeoutExpired:
        return False
    return True


def run_program(args: List[str], name: str, watch: Optional[Callable[[str], None]] = None,
                seconds: Optional[float] = None, errors: Optional[Dict[int, str]] = None) -> None:
    """Run an external program on an uploaded file, watch gets its output so far."""
    # a killed program leaves its temp files, this way they go with the job
    env = dict(os.environ, TMPDIR=os.path.dirname(os.path.abspath(name)))
    with tempfile.TemporaryFile() as log:
        try:
            process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=log,
                                       stderr=subprocess.DEVNULL, env=env,
                                       start_new_session=True)
        except FileNotFoundError:
            raise ValueError(f'{args[0]} is not installed on this server')
        try:
            end = time.monotonic() + (seconds or settings.PROGRAM_SECONDS)
            finished = False
            while not finished:
                finished = is_finished(process)
                if watch:
                    log.seek(0)
                    watch(log.read().decode('utf-8', 'replace'))
                if not finished and time.monotonic() > end:
                    raise ValueError(f'{os.path.basename(name)} takes too long, '
                                     'try a smaller file')
        finally:
            if process.poll() is None:
                # soffice is a shell script, the real program is its child
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    if errors and process.returncode in errors:
        raise ValueError(errors[process.returncode])
    if process.returncode:
        open_pdf(name)
        raise damaged(name)
