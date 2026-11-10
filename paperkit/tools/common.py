import os
import signal
import subprocess
import tempfile
import time
from collections.abc import Callable, Container, Iterator
from contextlib import contextmanager

from pypdf import PdfReader, PdfWriter

from paperkit import settings

# how many pages are done, and all pages
Progress = Callable[[int, int], None]


def parse_pages(text: str, total: int) -> set[int]:
    """Turn '1,4-6' into {1, 4, 5, 6}."""
    pages: set[int] = set()
    for part in text.split(','):
        start, dash, end = part.partition('-')
        try:
            first = int(start)
            last = int(end) if dash else first
        except ValueError:
            raise ValueError(f'can not read pages "{text}", use for example 1,4-6')
        if first > last:
            raise ValueError(f'"{part.strip()}" is backwards')
        if first < 1 or last > total:
            raise ValueError(f'no page {part.strip()}, the file has {total}')
        pages.update(range(first, last + 1))
    return pages


class NothingToDo(ValueError):
    """The file is fine, there is only no work for this tool."""


def damaged(name: str) -> ValueError:
    return ValueError(f'can not read {os.path.basename(name)}, the file is damaged')


def check_header(name: str) -> None:
    with open(name, 'rb') as f:
        if b'%PDF-' not in f.read(1024):
            raise ValueError(f'{os.path.basename(name)} is not a pdf file')


def open_pdf(name: str) -> PdfReader:
    check_header(name)
    try:
        reader = PdfReader(name, strict=False)
        if not reader.is_encrypted:
            reader.pages[0]
    except Exception:
        # pypdf can raise KeyError or TypeError too on a broken file
        raise damaged(name)
    if reader.is_encrypted:
        raise ValueError(f'{os.path.basename(name)} has a password')
    return reader


def check_output(inputs: list[str], output: str) -> None:
    if os.path.exists(output) and any(os.path.samefile(name, output) for name in inputs):
        raise ValueError(f'{output} is an input file, pick another name')


def save(writer: PdfWriter, output: str) -> None:
    try:
        with open(output, 'wb') as f:
            writer.write(f)
    except OSError:
        raise
    except Exception:
        os.remove(output)
        raise ValueError('can not save the result, a page is damaged')


@contextmanager
def only_pages(reader: PdfReader, wanted: Container[int]) -> Iterator[None]:
    """A link would take its page along, so the other pages are empty while we copy."""
    emptied = []
    for number, page in enumerate(reader.pages, 1):
        if number not in wanted and page.indirect_reference:
            real = page.indirect_reference.get_object()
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


def run_program(
    args: list[str],
    name: str,
    watch: Callable[[str], None] | None = None,
    seconds: float | None = None,
    errors: dict[int, str] | None = None,
) -> None:
    """Run an external program on an uploaded file, watch gets its output so far."""
    # a killed program leaves its temp files, this way they go with the job
    env = dict(os.environ, TMPDIR=os.path.dirname(os.path.abspath(name)))
    with tempfile.TemporaryFile() as log:
        try:
            process = subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.DEVNULL,
                env=env,
                start_new_session=True,
            )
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
                    raise ValueError(f'{os.path.basename(name)} takes too long, try a smaller file')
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
