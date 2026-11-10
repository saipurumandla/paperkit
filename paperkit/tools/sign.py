import logging
import os
import zlib
from io import BytesIO

import pikepdf
from asn1crypto import keys, x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import pkcs12
from PIL import Image
from pyhanko.pdf_utils.images import PdfImage
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.pdf_utils.layout import AxisAlignment, SimpleBoxLayoutRule
from pyhanko.pdf_utils.misc import PdfError
from pyhanko.sign import signers
from pyhanko.sign.fields import SigFieldSpec
from pyhanko.sign.general import SigningError
from pyhanko.stamp import StaticStampStyle
from pyhanko_certvalidator.registry import SimpleCertificateStore

from paperkit.tools.common import check_output, damaged, open_pdf
from paperkit.tools.redact import parse_boxes
from paperkit.tools.stamp import Box, inherited, on_page, place_object

MAX_PIXELS = 10 * 1000 * 1000
MIDDLE = AxisAlignment.ALIGN_MID
# it writes errors with file names
logging.getLogger('pyhanko').setLevel(logging.CRITICAL)


def load_key(data: bytes, password: str) -> signers.SimpleSigner:
    try:
        key, certificate, others = pkcs12.load_key_and_certificates(data, password.encode() or None)
    except (ValueError, TypeError):
        raise ValueError('can not open the key file, wrong password or not a .p12 or .pfx file')
    if key is None or certificate is None:
        raise ValueError('the key file needs a private key and its certificate')
    der = serialization.Encoding.DER
    store = SimpleCertificateStore()
    store.register_multiple(x509.Certificate.load(other.public_bytes(der)) for other in others)
    try:
        return signers.SimpleSigner(
            signing_cert=x509.Certificate.load(certificate.public_bytes(der)),
            signing_key=keys.PrivateKeyInfo.load(
                key.private_bytes(
                    der, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
                )
            ),
            cert_registry=store,
        )
    except (ValueError, SigningError):
        raise ValueError('this kind of key is not supported, use rsa')


def prepare(name: str, output: str) -> int:
    """Counts the signatures. A file without one is written new, so old mistakes are gone."""
    with pikepdf.open(name) as pdf:
        signed = sum(
            '/ByteRange' in thing for thing in pdf.objects if isinstance(thing, pikepdf.Dictionary)
        )
        if not signed:
            pdf.save(output, fix_metadata_version=False)
    if signed:
        # any change would break the signatures that are there
        with open(name, 'rb') as source, open(output, 'wb') as target:
            target.write(source.read())
    return signed


def open_picture(data: bytes, turn: int) -> Image.Image:
    """The signature as a picture, turned like the page."""
    try:
        image = Image.open(BytesIO(data))
        if image.format not in ('PNG', 'JPEG') or image.width * image.height > MAX_PIXELS:
            raise ValueError
        return image.convert('RGBA').rotate(turn, expand=True)
    except Exception:
        # pillow can raise anything on a broken picture
        raise ValueError('can not read the picture of the signature, use a small png or jpg')


def find_place(pdf: pikepdf.Pdf, text: str) -> tuple[int, Box, int]:
    """Returns page number, box on the real page and how far the page is turned."""
    boxes = parse_boxes(text, len(pdf.pages))
    if sum(len(found) for found in boxes.values()) != 1:
        raise ValueError('the signature can have only one place')
    number, found = list(boxes.items())[0]
    page = pdf.pages[number - 1]
    turn = inherited(page, '/Rotate')
    return number, on_page(page, found[0]), 0 if turn is None else int(turn) % 360


def picture_object(pdf: pikepdf.Pdf, image: Image.Image) -> pikepdf.Object:
    def pack(part: Image.Image, colors: pikepdf.Object) -> pikepdf.Object:
        stream = pikepdf.Stream(pdf, zlib.compress(part.tobytes()))
        stream.Type, stream.Subtype = pikepdf.Name.XObject, pikepdf.Name.Image
        stream.Width, stream.Height, stream.BitsPerComponent = part.width, part.height, 8
        stream.ColorSpace, stream.Filter = colors, pikepdf.Name.FlateDecode
        return stream

    picture = pack(image.convert('RGB'), pikepdf.Name.DeviceRGB)
    picture.SMask = pdf.make_indirect(pack(image.split()[3], pikepdf.Name.DeviceGray))
    return picture


def draw_picture(name: str, output: str, picture: bytes, place: str) -> None:
    with pikepdf.open(name) as pdf:
        number, (x1, y1, x2, y2), turn = find_place(pdf, place)
        image = open_picture(picture, turn)
        scale = min((x2 - x1) / image.width, (y2 - y1) / image.height)
        width, height = image.width * scale, image.height * scale
        place_object(
            pdf,
            pdf.pages[number - 1],
            picture_object(pdf, image),
            (width, 0, 0, height, (x1 + x2 - width) / 2, (y1 + y2 - height) / 2),
        )
        pdf.save(output, fix_metadata_version=False)


def sign_with_key(
    source: str,
    output: str,
    signer: signers.SimpleSigner,
    field: str,
    reason: str,
    picture: bytes,
    place: str,
) -> None:
    spec: SigFieldSpec | None = None
    style = None
    if picture:
        with pikepdf.open(source) as pdf:
            number, box, turn = find_place(pdf, place)
        spec = SigFieldSpec(field, on_page=number - 1, box=tuple(round(x) for x in box))
        style = StaticStampStyle(
            border_width=0,
            background=PdfImage(open_picture(picture, turn)),
            background_layout=SimpleBoxLayoutRule(MIDDLE, MIDDLE),
        )
    settings = signers.PdfSignatureMetadata(
        field_name=field, md_algorithm='sha256', reason=' '.join(reason.split())[:200] or None
    )
    with open(source, 'rb') as f, open(output, 'wb') as target:
        signers.PdfSigner(settings, signer=signer, stamp_style=style, new_field_spec=spec).sign_pdf(
            IncrementalPdfFileWriter(f), output=target
        )


def sign(
    name: str,
    output: str,
    key: bytes = b'',
    password: str = '',
    reason: str = '',
    picture: bytes = b'',
    place: str = '',
) -> None:
    """With a key file it is a real signature, without one only a picture on the page."""
    check_output([name], output)
    open_pdf(name)
    if not key and not picture:
        raise ValueError('draw your signature or choose your key file')
    if picture and not place.strip():
        raise ValueError('say where the signature goes')
    signer = load_key(key, password) if key else None
    plain = output + '-plain'
    try:
        signed = prepare(name, plain)
        if signer:
            sign_with_key(plain, output, signer, f'Signature{signed + 1}', reason, picture, place)
        elif signed:
            raise ValueError('this file is signed, a picture would break the signature')
        else:
            draw_picture(plain, output, picture, place)
    except SigningError:
        os.remove(output)
        raise ValueError('this file does not allow another signature')
    except (PdfError, pikepdf.PdfError, TypeError, AttributeError, KeyError, IndexError):
        raise damaged(name)
