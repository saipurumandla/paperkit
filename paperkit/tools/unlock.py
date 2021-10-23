import pikepdf

from paperkit.tools.common import check_header, check_output, damaged, open_pdf


def unlock(name: str, output: str, password: str = '') -> None:
    """Needs the right password, only a print or copy lock opens without one."""
    check_header(name)
    check_output([name], output)
    try:
        pdf = pikepdf.open(name, password=password)
        if not pdf.is_encrypted:
            raise ValueError('this file has no password')
        pdf.save(output, fix_metadata_version=False)
    except pikepdf.PasswordError:
        raise ValueError('this password is wrong' if password
                         else 'this file opens only with its password')
    except pikepdf.PdfError:
        raise damaged(name)
    open_pdf(output)
