import base64
import re
import zlib
from collections.abc import Iterable, Iterator
from io import BytesIO

import pikepdf
from PIL import Image

from paperkit.tools.common import check_output, damaged, open_pdf

# xmp data, data of the drawing program, small old pictures of the page
PRIVATE_KEYS = ('/Metadata', '/PieceInfo', '/LastModified', '/Thumb', '/AF')
SCRIPT_KEYS = ('/AA', '/JS')
COMMENT_KEYS = ('/T', '/M', '/CreationDate', '/NM')
# exif and xmp, photoshop, comment
JPEG_PARTS = (0xE1, 0xED, 0xFE)
GPS = 0x8825
INFO_NAMES = {
    '/Author': 'Author',
    '/Title': 'Title',
    '/Subject': 'Subject',
    '/Keywords': 'Keywords',
    '/Creator': 'Written with',
    '/Producer': 'Pdf made with',
    '/CreationDate': 'Made on',
    '/ModDate': 'Changed on',
}
BROKEN = (pikepdf.PdfError, TypeError, AttributeError, KeyError, ValueError, IndexError, zlib.error)
DECODERS = {
    '/ASCII85Decode': lambda data: base64.a85decode(data.strip().rsplit(b'~>', 1)[0]),
    '/FlateDecode': zlib.decompress,
}


def all_objects(pdf: pikepdf.Pdf) -> Iterator[pikepdf.Object]:
    """Every dictionary and stream in the file, each one only once."""
    seen = set()
    waiting = [pdf.trailer]
    while waiting:
        thing = waiting.pop()
        if isinstance(thing, pikepdf.Array):
            waiting += list(thing)
            continue
        if not isinstance(thing, (pikepdf.Dictionary, pikepdf.Stream)):
            continue
        if thing.is_indirect:
            if thing.objgen in seen:
                continue
            seen.add(thing.objgen)
        yield thing
        waiting += [thing[key] for key in thing.keys()]


def is_comment(thing: pikepdf.Object) -> bool:
    return '/Subtype' in thing and '/Rect' in thing and thing.Subtype not in ('/Widget', '/Link')


def jpeg_bytes(thing: pikepdf.Object) -> bytes | None:
    """The jpeg file inside of an image, None for other things."""
    if not isinstance(thing, pikepdf.Stream) or '/Filter' not in thing:
        return None
    names = thing.Filter if isinstance(thing.Filter, pikepdf.Array) else [thing.Filter]
    names = [str(name) for name in names]
    if names[-1:] != ['/DCTDecode'] or not set(names[:-1]) <= set(DECODERS):
        return None
    data = thing.read_raw_bytes()
    for name in names[:-1]:
        data = DECODERS[name](data)
    return data


def split_jpeg(data: bytes) -> tuple[list[tuple[int, bytes]], bytes]:
    """Returns the parts before the picture as (marker, bytes), and the picture."""
    parts: list[tuple[int, bytes]] = []
    place = 2
    if data[:2] != b'\xff\xd8':
        return parts, data
    while place + 3 < len(data) and data[place] == 0xFF:
        marker = data[place + 1]
        end = place + 2 + int.from_bytes(data[place + 2 : place + 4], 'big')
        if marker == 0xDA or end <= place + 2 or end > len(data):
            break
        parts.append((marker, data[place:end]))
        place = end
    return parts, data[place:]


def clean_jpeg(stream: pikepdf.Object) -> None:
    data = jpeg_bytes(stream)
    if data is None:
        return
    parts, picture = split_jpeg(data)
    if any(marker in JPEG_PARTS for marker, part in parts):
        data = (
            b'\xff\xd8'
            + b''.join(part for marker, part in parts if marker not in JPEG_PARTS)
            + picture
        )
        options = stream.get('/DecodeParms')
        if isinstance(options, pikepdf.Array):
            options = options[-1]
        stream.write(data, filter=pikepdf.Name.DCTDecode, decode_parms=options)


def remove_keys(thing: pikepdf.Object, keys: Iterable[str]) -> None:
    for key in keys:
        if key in thing:
            del thing[key]


def clean(pdf: pikepdf.Pdf) -> None:
    for thing in all_objects(pdf):
        remove_keys(thing, PRIVATE_KEYS)
        if '/S' in thing and str(thing.S) in ('/JavaScript', '/Launch'):
            thing.S = pikepdf.Name.Nothing
        remove_keys(thing, SCRIPT_KEYS)
        if is_comment(thing):
            remove_keys(thing, COMMENT_KEYS)
        if '/Annots' in thing:
            thing.Annots = pikepdf.Array(
                [
                    note
                    for note in thing.Annots
                    if not ('/Subtype' in note and note.Subtype == '/FileAttachment')
                ]
            )
        clean_jpeg(thing)
    if '/Names' in pdf.Root:
        remove_keys(pdf.Root.Names, ['/EmbeddedFiles', '/JavaScript'])
    remove_keys(pdf.Root, ['/Collection'])
    remove_keys(pdf.trailer, ['/Info', '/ID'])


def readable(value: pikepdf.Object) -> str:
    text = ''.join(c if c.isprintable() else ' ' for c in str(value)).strip()
    date = re.match(r'D:(\d{4})(\d\d)(\d\d)(\d\d)?(\d\d)?', text)
    if date:
        year, month, day, hour, minute = date.groups()
        text = f'{year}-{month}-{day}' + (f' {hour}:{minute}' if minute else '')
    return text[:200]


def has_place(photo: bytes) -> bool:
    try:
        return bool(Image.open(BytesIO(photo))._getexif().get(GPS))
    except Exception:
        # pillow can raise anything on broken exif
        return False


def look(pdf: pikepdf.Pdf) -> list[tuple[str, str]]:
    found = []
    info = pdf.trailer.get('/Info') if '/Info' in pdf.trailer else {}
    order = list(INFO_NAMES)
    for key in sorted(info.keys(), key=lambda k: (order.index(k) if k in order else 99, k)):
        if isinstance(info[key], pikepdf.String) and readable(info[key]):
            found.append((INFO_NAMES.get(key, key.strip('/')), readable(info[key])))
    people, attached, scripts, photos, places, programs, xmp = set(), set(), 0, 0, 0, 0, False
    for thing in all_objects(pdf):
        if '/EF' in thing:
            names = [thing[key] for key in ('/UF', '/F') if key in thing]
            attached.add(readable(names[0]) if names else 'without name')
        if '/JS' in thing:
            scripts += 1
        if '/PieceInfo' in thing:
            programs += 1
        if '/Metadata' in thing:
            xmp = True
        if is_comment(thing) and '/T' in thing:
            people.add(readable(thing.T))
        photo = jpeg_bytes(thing)
        if photo and any(marker in JPEG_PARTS for marker, part in split_jpeg(photo)[0]):
            photos += 1
            places += has_place(photo)
    for name, value in [
        ('Names in comments', ', '.join(sorted(people))),
        ('Attached files', ', '.join(sorted(attached))),
        ('Scripts', scripts),
        ('Photos with camera data', photos),
        ('Photos with the place where they were taken', places),
        ('Data of a drawing program', programs and 'yes'),
        ('A second copy of title, author and dates', xmp and 'yes'),
    ]:
        if value:
            found.append((name, str(value)))
    return found


def count_old_versions(name: str) -> int:
    with open(name, 'rb') as f:
        data = f.read()
    # a linearized file has two from the start
    versions = len(re.findall(rb'startxref\s{1,9}[1-9]', data))
    return max(0, versions - 1)


def find_hidden_data(name: str) -> list[tuple[str, str]]:
    """Returns a list of (what it is, value)."""
    open_pdf(name)
    try:
        found = look(pikepdf.open(name))
    except BROKEN:
        raise damaged(name)
    old = count_old_versions(name)
    if old:
        found.append(('Old versions of the file', str(old)))
    return found


def remove_hidden_data(name: str, output: str) -> None:
    check_output([name], output)
    open_pdf(name)
    try:
        pdf = pikepdf.open(name)
        clean(pdf)
        # objects that nothing points to, like old versions, are not written
        pdf.save(output, fix_metadata_version=False)
    except BROKEN:
        raise damaged(name)
