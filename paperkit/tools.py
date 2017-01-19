import os

from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter


def parse_pages(text, total):
    """Turn '1,4-6' into {1, 4, 5, 6}."""
    pages = set()
    for part in text.split(','):
        first, dash, last = part.partition('-')
        try:
            first = int(first)
            last = int(last) if dash else first
        except ValueError:
            raise ValueError('cant read pages "{}", use for example 1,4-6'.format(text))
        if first > last:
            raise ValueError('"{}" is backwards'.format(part.strip()))
        if first < 1 or last > total:
            raise ValueError('no page {}, the file has {}'.format(part.strip(), total))
        pages.update(range(first, last + 1))
    return pages


def damaged(name):
    return ValueError('cant read {}, the file is damaged'.format(os.path.basename(name)))


def open_pdf(name):
    with open(name, 'rb') as f:
        if b'%PDF-' not in f.read(1024):
            raise ValueError('{} is not a pdf file'.format(os.path.basename(name)))
    try:
        reader = PdfFileReader(name, strict=False)
        if not reader.isEncrypted:
            reader.getPage(0)
    except Exception:
        # pypdf2 can raise KeyError or TypeError too on a broken file
        raise damaged(name)
    if reader.isEncrypted:
        raise ValueError('{} has a password'.format(os.path.basename(name)))
    return reader


def check_output(inputs, output):
    if os.path.exists(output) and any(os.path.samefile(name, output) for name in inputs):
        raise ValueError('{} is an input file, pick another name'.format(output))


def save(writer, output):
    try:
        with open(output, 'wb') as f:
            writer.write(f)
    except OSError:
        raise
    except Exception:
        os.remove(output)
        raise ValueError('cant save the result, a page is damaged')


def merge(inputs, output):
    check_output(inputs, output)
    merger = PdfFileMerger()
    for name in inputs:
        reader = open_pdf(name)
        try:
            merger.append(reader)
        except Exception:
            raise damaged(name)
    save(merger, output)
    merger.close()


def split(name, outdir, every=1):
    if every < 1:
        raise ValueError('need at least 1 page in each file')
    reader = open_pdf(name)
    base = os.path.splitext(os.path.basename(name))[0]
    total = reader.getNumPages()
    os.makedirs(outdir, exist_ok=True)
    files = []
    for start in range(0, total, every):
        writer = PdfFileWriter()
        for i in range(start, min(start + every, total)):
            writer.addPage(reader.getPage(i))
        path = os.path.join(outdir, '{}-{}.pdf'.format(base, len(files) + 1))
        save(writer, path)
        files.append(path)
    return files


def rotate(name, output, angle, pages=None):
    if angle not in (90, 180, 270):
        raise ValueError('angle must be 90, 180 or 270')
    check_output([name], output)
    reader = open_pdf(name)
    if pages:
        wanted = parse_pages(pages, reader.getNumPages())
    else:
        wanted = range(1, reader.getNumPages() + 1)
    writer = PdfFileWriter()
    for number, page in enumerate(reader.pages, 1):
        if number in wanted:
            page.rotateClockwise(angle)
        writer.addPage(page)
    save(writer, output)


def remove(name, output, pages):
    check_output([name], output)
    reader = open_pdf(name)
    unwanted = parse_pages(pages, reader.getNumPages())
    writer = PdfFileWriter()
    for number, page in enumerate(reader.pages, 1):
        if number not in unwanted:
            writer.addPage(page)
    if writer.getNumPages() == 0:
        raise ValueError('cant remove every page')
    save(writer, output)
