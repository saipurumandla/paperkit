from pypdf import PdfWriter

from paperkit.tools.common import check_output, open_pdf, save


def add_password(name: str, output: str, password: str) -> None:
    if not password:
        raise ValueError('type a password')
    if len(password) > 32:
        raise ValueError('pdf passwords have at most 32 characters')
    if not all(' ' <= c <= '~' for c in password):
        raise ValueError('use only english letters, numbers and signs in the password')
    check_output([name], output)
    writer = PdfWriter()
    for page in open_pdf(name).pages:
        writer.add_page(page)
    writer.encrypt(password, algorithm='RC4-128')
    save(writer, output)
