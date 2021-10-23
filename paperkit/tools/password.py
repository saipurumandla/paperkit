from typing import Union

import PyPDF2.generic
import PyPDF2.utils
from Crypto.Cipher import ARC4
from PyPDF2 import PdfFileWriter

from paperkit.tools.common import check_output, open_pdf, save


def fast_rc4(key: Union[str, bytes], data: Union[str, bytes]) -> bytes:
    raw_key, raw_data = [x.encode('latin-1') if isinstance(x, str) else bytes(x)
                         for x in (key, data)]
    return ARC4.new(raw_key).encrypt(raw_data)


# the one in pypdf2 needs minutes for a scan
PyPDF2.utils.RC4_encrypt = PyPDF2.generic.RC4_encrypt = fast_rc4


def add_password(name: str, output: str, password: str) -> None:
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
