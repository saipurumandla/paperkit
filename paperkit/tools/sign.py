import logging
import os

import pikepdf
from asn1crypto import keys, x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import pkcs12
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.pdf_utils.misc import PdfError
from pyhanko.sign import signers
from pyhanko.sign.general import SigningError
from pyhanko_certvalidator.registry import SimpleCertificateStore

from paperkit.tools.common import check_output, damaged, open_pdf

# it writes errors with file names
logging.getLogger('pyhanko').setLevel(logging.CRITICAL)


def load_key(data: bytes, password: str) -> signers.SimpleSigner:
    try:
        key, certificate, others = pkcs12.load_key_and_certificates(data, password.encode() or None)
    except (ValueError, TypeError):
        raise ValueError('cant open the key file, wrong password or not a .p12 or .pfx file')
    if key is None or certificate is None:
        raise ValueError('the key file needs a private key and its certificate')
    der = serialization.Encoding.DER
    store = SimpleCertificateStore()
    store.register_multiple(x509.Certificate.load(other.public_bytes(der)) for other in others)
    try:
        return signers.SimpleSigner(
            signing_cert=x509.Certificate.load(certificate.public_bytes(der)),
            signing_key=keys.PrivateKeyInfo.load(key.private_bytes(
                der, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())),
            cert_registry=store)
    except (ValueError, SigningError):
        raise ValueError('this kind of key is not supported, use rsa')


def prepare(name: str, output: str) -> int:
    """Counts the signatures. A file without one is written new, so old mistakes are gone."""
    with pikepdf.open(name) as pdf:
        signed = sum('/ByteRange' in thing for thing in pdf.objects
                     if isinstance(thing, pikepdf.Dictionary))
        if not signed:
            pdf.save(output, fix_metadata_version=False)
    if signed:
        # any change would break the signatures that are there
        with open(name, 'rb') as source, open(output, 'wb') as target:
            target.write(source.read())
    return signed


def sign(name: str, output: str, key: bytes, password: str = '', reason: str = '') -> None:
    check_output([name], output)
    open_pdf(name)
    if not key:
        raise ValueError('choose your key file too')
    signer = load_key(key, password)
    plain = output + '-plain'
    try:
        signed = prepare(name, plain)
        with open(plain, 'rb') as source, open(output, 'wb') as target:
            signers.sign_pdf(
                IncrementalPdfFileWriter(source),
                signers.PdfSignatureMetadata(field_name=f'Signature{signed + 1}',
                                             md_algorithm='sha256',
                                             reason=' '.join(reason.split())[:200] or None),
                signer=signer, output=target)
    except SigningError:
        os.remove(output)
        raise ValueError('this file does not allow another signature')
    except (PdfError, pikepdf.PdfError, TypeError, AttributeError, KeyError, IndexError):
        raise damaged(name)
