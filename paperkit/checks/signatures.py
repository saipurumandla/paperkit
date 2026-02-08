import logging
from typing import NamedTuple

from asn1crypto import x509
from pyhanko.pdf_utils.misc import PdfError
from pyhanko.pdf_utils.reader import PdfFileReader
from pyhanko.sign.diff_analysis import ModificationLevel
from pyhanko.sign.fields import enumerate_sig_fields
from pyhanko.sign.general import SigningError
from pyhanko.sign.validation import validate_pdf_signature
from pyhanko.sign.validation.pdf_embedded import EmbeddedPdfSignature
from pyhanko.sign.validation.status import PdfSignatureStatus, SignatureCoverageLevel
from pyhanko_certvalidator import ValidationContext

from paperkit.tools.common import damaged, open_pdf

logging.getLogger('pyhanko').setLevel(logging.CRITICAL)
logging.getLogger('pyhanko_certvalidator').setLevel(logging.CRITICAL)

SAME, SIGNED_AGAIN, ADDED = 'same', 'signed again', 'added'
CHANGED, PART, UNKNOWN = 'changed', 'part', 'unknown'
SENTENCES = {
    SAME: 'The file was not changed after this signature.',
    SIGNED_AGAIN: 'The signed part is the same. Later somebody signed or filled in a form field.',
    ADDED: 'The file was changed after this signature. Maybe you see something nobody signed.',
    CHANGED: 'The signed part was changed or damaged. Do not trust this signature.',
    PART: 'The signature is only for a part of the file. Do not trust what you see.',
    UNKNOWN: 'Paperkit can not check this kind of signature.',
}


class Signature(NamedTuple):
    state: str
    name: str = ''
    company: str = ''
    email: str = ''
    issuer: str = ''
    homemade: bool = False
    time: str = ''
    expired: bool = False
    reason: str = ''
    page: int | None = None


class Report(NamedTuple):
    signatures: list[Signature]
    empty: int
    stamps: int


def one(value: object) -> str:
    if isinstance(value, list):
        value = value[0] if value else ''
    return ' '.join(str(value or '').split())[:200]


def find_state(status: PdfSignatureStatus) -> str:
    if not status.intact or not status.valid:
        return CHANGED
    if status.coverage == SignatureCoverageLevel.ENTIRE_FILE:
        return SAME
    if status.coverage != SignatureCoverageLevel.ENTIRE_REVISION:
        return PART
    allowed = (
        ModificationLevel.NONE,
        ModificationLevel.LTA_UPDATES,
        ModificationLevel.FORM_FILLING,
    )
    if status.docmdp_ok and status.modification_level in allowed:
        return SIGNED_AGAIN
    return ADDED


def find_email(certificate: x509.Certificate) -> str:
    for name in certificate.subject_alt_name_value or []:
        if name.name == 'rfc822_name':
            return one(name.native)
    return one(certificate.subject.native.get('email_address'))


def find_page(reader: PdfFileReader, signature: EmbeddedPdfSignature) -> int | None:
    """Only when there is something to see on the page."""
    field = signature.sig_field
    left, top, right, bottom = [float(x) for x in field.get('/Rect', [0, 0, 0, 0])]
    if left == right or top == bottom or '/P' not in field:
        return None
    wanted = field.raw_get('/P')
    for number in range(int(reader.root['/Pages']['/Count'])):
        if reader.find_page_for_modification(number)[0].reference == wanted.reference:
            return number + 1
    return None


def check_one(reader: PdfFileReader, signature: EmbeddedPdfSignature) -> Signature:
    try:
        # no list of trusted names and no network, so this is only about the file
        context = ValidationContext(trust_roots=[], allow_fetching=False)
        status = validate_pdf_signature(signature, signer_validation_context=context)
        state = find_state(status)
    except (SigningError, PdfError, ValueError, KeyError, TypeError):
        state = UNKNOWN
    certificate: x509.Certificate | None = signature.signer_cert
    if certificate is None:
        return Signature(state)
    who, issuer = certificate.subject.native, certificate.issuer.native
    time = signature.self_reported_timestamp
    return Signature(
        state,
        one(who.get('common_name')) or one(certificate.subject.human_friendly),
        one(who.get('organization_name')),
        find_email(certificate),
        one(issuer.get('common_name') or issuer.get('organization_name')),
        certificate.self_issued,
        f'{time:%-d %B %Y, %H:%M}' if time else '',
        bool(time) and not certificate.not_valid_before <= time <= certificate.not_valid_after,
        one(signature.sig_object.get('/Reason')),
        find_page(reader, signature),
    )


def check_signatures(name: str) -> Report:
    open_pdf(name)
    try:
        with open(name, 'rb') as f:
            reader = PdfFileReader(f, strict=False)
            found = [check_one(reader, one) for one in reader.embedded_regular_signatures]
            empty = len(list(enumerate_sig_fields(reader, filled_status=False)))
            return Report(found, empty, len(reader.embedded_timestamp_signatures))
    except (PdfError, ValueError, TypeError, AttributeError, KeyError, IndexError, RecursionError):
        raise damaged(name)


def write_signatures(report: Report, output: str) -> None:
    lines = []
    for one in report.signatures:
        lines += [one.name or 'No name', SENTENCES[one.state]]
        lines += [
            f'{title}: {text}'
            for title, text in (
                ('Company', one.company),
                ('Email', one.email),
                ('Signed', one.time),
                ('Reason', one.reason),
                ('Name from', 'the signer' if one.homemade else one.issuer),
            )
            if text
        ]
        lines.append('')
    if not lines:
        lines = ['No signature found.', '']
    lines.append('Not checked: if the name is real and if the certificate was blocked.')
    with open(output, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
