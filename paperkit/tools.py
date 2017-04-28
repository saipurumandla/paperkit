import os
import subprocess
from io import BytesIO

import PyPDF2.generic
import PyPDF2.utils
from Crypto.Cipher import ARC4
from PIL import Image
from PyPDF2 import PdfFileMerger, PdfFileReader, PdfFileWriter
from PyPDF2.pdf import PageObject
from weasyprint import HTML

from paperkit.fetch import fetch

PAPERS = {'a4': (595, 842), 'letter': (612, 792)}
MARGIN = 20
MAX_PIXELS = 60 * 1000 * 1000
PROGRAM_SECONDS = 60
LEVELS = {'light': '/printer', 'normal': '/ebook', 'strong': '/screen'}
TURNS = {3: Image.ROTATE_180, 6: Image.ROTATE_270, 8: Image.ROTATE_90}


def fast_rc4(key, data):
    key, data = [x.encode('latin-1') if isinstance(x, str) else bytes(x)
                 for x in (key, data)]
    return ARC4.new(key).encrypt(data)


# the one in pypdf2 needs minutes for a scan
PyPDF2.utils.RC4_encrypt = PyPDF2.generic.RC4_encrypt = fast_rc4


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


def run_program(args, name):
    """Run an external program on an uploaded file."""
    try:
        subprocess.check_call(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=PROGRAM_SECONDS)
    except FileNotFoundError:
        raise ValueError('{} is not installed on this server'.format(args[0]))
    except subprocess.TimeoutExpired:
        raise ValueError('{} takes too long, try a smaller file'.format(os.path.basename(name)))
    except subprocess.CalledProcessError:
        open_pdf(name)
        raise damaged(name)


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


def exif_turn(image):
    # phones save the photo lying and only write orientation in exif
    try:
        return TURNS.get(image._getexif()[274])
    except Exception:
        return None


def open_image(name):
    """Opens a photo the right way up, without transparent parts."""
    try:
        image = Image.open(name)
        too_big = image.width * image.height > MAX_PIXELS
        if not too_big:
            image.load()
    except Exception:
        raise damaged(name)
    if too_big:
        raise ValueError('{} has too many pixels'.format(os.path.basename(name)))
    turn = exif_turn(image)
    if turn is not None:
        image = image.transpose(turn)
    if image.mode in ('RGBA', 'LA', 'P'):
        image = image.convert('RGBA')
        paper = Image.new('RGB', image.size, 'white')
        paper.paste(image, mask=image.split()[3])
        return paper
    return image.convert('RGB')


def put_on_paper(image_page, paper):
    width, height = PAPERS[paper]
    image_width = float(image_page.mediaBox.getWidth())
    image_height = float(image_page.mediaBox.getHeight())
    if image_width > image_height:
        width, height = height, width
    scale = min((width - 2 * MARGIN) / image_width, (height - 2 * MARGIN) / image_height)
    page = PageObject.createBlankPage(None, width, height)
    page.mergeScaledTranslatedPage(image_page, scale,
                                   (width - image_width * scale) / 2,
                                   (height - image_height * scale) / 2)
    return page


def images_to_pdf(inputs, output, paper=None):
    if paper and paper not in PAPERS:
        raise ValueError('paper must be a4 or letter')
    check_output(inputs, output)
    writer = PdfFileWriter()
    for name in inputs:
        data = BytesIO()
        open_image(name).save(data, 'PDF', resolution=150, quality=90)
        page = PdfFileReader(data).getPage(0)
        writer.addPage(put_on_paper(page, paper) if paper else page)
    save(writer, output)


def extract_images(name, outdir):
    os.makedirs(outdir, exist_ok=True)
    run_program(['pdfimages', '-j', '-png', name, os.path.join(outdir, 'image')], name)
    files = [os.path.join(outdir, f) for f in sorted(os.listdir(outdir))]
    if not files:
        raise ValueError('no images in {}'.format(os.path.basename(name)))
    return files


def compress(name, output, level='normal'):
    if level not in LEVELS:
        raise ValueError('level must be light, normal or strong')
    check_output([name], output)
    pages = open_pdf(name).getNumPages()
    with open(name, 'rb') as f:
        # ghostscript runs anything else as a postscript program
        if f.read(5) != b'%PDF-':
            raise damaged(name)
    run_program(['gs', '-q', '-dSAFER', '-dBATCH', '-dNOPAUSE', '-sDEVICE=pdfwrite',
                 '-dPDFSETTINGS=' + LEVELS[level], '-sOutputFile=' + output, name], name)
    if open_pdf(output).getNumPages() != pages:
        raise damaged(name)
    if os.path.getsize(output) >= os.path.getsize(name):
        raise ValueError('{} does not get smaller with this'.format(os.path.basename(name)))


def add_password(name, output, password):
    if not password:
        raise ValueError('type a password')
    if len(password) > 32:
        raise ValueError('pdf passwords have at most 32 characters')
    if not all(' ' <= c <= '~' for c in password):
        raise ValueError('use only english letters, numbers and signs in the password')
    check_output([name], output)
    writer = PdfFileWriter()
    for page in open_pdf(name).pages:
        writer.addPage(page)
    writer.encrypt(password)
    save(writer, output)


def web_page_to_pdf(url, output):
    url = url.strip()
    if '://' not in url:
        url = 'http://' + url
    try:
        result = fetch(url)
        content = result['string'] if 'string' in result else result['file_obj'].read()
    except Exception:
        raise ValueError('cant open {}'.format(url))
    if result['mime_type'] not in ('text/html', 'application/xhtml+xml'):
        raise ValueError('{} is not a web page'.format(url))
    page = HTML(string=content, encoding=result['encoding'],
                base_url=result['redirected_url'], url_fetcher=fetch)
    try:
        page.write_pdf(output)
    except OSError:
        raise
    except Exception:
        # weasyprint give up on some big pages with an assert
        raise ValueError('cant make a pdf of {}, the page is too complex'.format(url))
