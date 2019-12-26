import base64
import zlib

import pikepdf

from paperkit.tools.common import check_output, damaged, open_pdf

# xmp data, data of the drawing program, small old pictures of the page
PRIVATE_KEYS = ('/Metadata', '/PieceInfo', '/LastModified', '/Thumb', '/AF')
SCRIPT_KEYS = ('/AA', '/JS')
COMMENT_KEYS = ('/T', '/M', '/CreationDate', '/NM')
# exif and xmp, photoshop, comment
JPEG_PARTS = (0xe1, 0xed, 0xfe)
DECODERS = {
    '/ASCII85Decode': lambda data: base64.a85decode(data.strip().rsplit(b'~>', 1)[0]),
    '/FlateDecode': zlib.decompress,
}


def all_objects(pdf):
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


def is_comment(thing):
    return ('/Subtype' in thing and '/Rect' in thing
            and thing.Subtype not in ('/Widget', '/Link'))


def jpeg_bytes(thing):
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


def split_jpeg(data):
    """Returns the parts before the picture as (marker, bytes), and the picture."""
    parts, place = [], 2
    if data[:2] != b'\xff\xd8':
        return parts, data
    while place + 3 < len(data) and data[place] == 0xff:
        marker = data[place + 1]
        end = place + 2 + int.from_bytes(data[place + 2:place + 4], 'big')
        if marker == 0xda or end <= place + 2 or end > len(data):
            break
        parts.append((marker, data[place:end]))
        place = end
    return parts, data[place:]


def clean_jpeg(stream):
    data = jpeg_bytes(stream)
    if data is None:
        return
    parts, picture = split_jpeg(data)
    if any(marker in JPEG_PARTS for marker, part in parts):
        data = b'\xff\xd8' + b''.join(part for marker, part in parts
                                      if marker not in JPEG_PARTS) + picture
        options = stream.get('/DecodeParms')
        if isinstance(options, pikepdf.Array):
            options = options[-1]
        stream.write(data, filter=pikepdf.Name.DCTDecode, decode_parms=options)


def remove_keys(thing, keys):
    for key in keys:
        if key in thing:
            del thing[key]


def clean(pdf):
    for thing in all_objects(pdf):
        remove_keys(thing, PRIVATE_KEYS)
        if '/S' in thing and str(thing.S) in ('/JavaScript', '/Launch'):
            thing.S = pikepdf.Name.Nothing
        remove_keys(thing, SCRIPT_KEYS)
        if is_comment(thing):
            remove_keys(thing, COMMENT_KEYS)
        if '/Annots' in thing:
            thing.Annots = pikepdf.Array([
                note for note in thing.Annots
                if not ('/Subtype' in note and note.Subtype == '/FileAttachment')])
        clean_jpeg(thing)
    if '/Names' in pdf.root:
        remove_keys(pdf.root.Names, ['/EmbeddedFiles', '/JavaScript'])
    remove_keys(pdf.root, ['/Collection'])
    remove_keys(pdf.trailer, ['/Info', '/ID'])


def remove_hidden_data(name, output):
    check_output([name], output)
    open_pdf(name)
    try:
        pdf = pikepdf.open(name)
        clean(pdf)
        # objects that nothing points to, like old versions, are not written
        pdf.save(output, fix_metadata_version=False)
    except (pikepdf.PdfError, TypeError, AttributeError, KeyError, ValueError, IndexError,
            zlib.error):
        raise damaged(name)
