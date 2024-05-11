import os
import re
import zipfile
import zlib
from xml.etree import ElementTree

from paperkit import settings
from paperkit.tools.common import damaged, open_pdf, run_program

MAX_UNPACKED = 500 * 1024 * 1024
LINKED = 'the document loads pictures or text from another place, put them inside first'
OPTIONS = [
    ('Office.Common/Security/Scripting', 'BlockUntrustedRefererLinks', 'true'),
    ('Office.Common/Security/Scripting', 'MacroSecurityLevel', '3'),
    ('Office.Writer/Content/Update', 'Link', '0'),
    ('Office.Calc/Content/Update', 'Link', '1'),
    # a proxy that does not exist, so a document cant reach the network
    ('Inet/Settings', 'ooInetProxyType', '1'),
    ('Inet/Settings', 'ooInetNoProxy', ''),
    ('Inet/Settings', 'ooInetHTTPProxyName', '127.0.0.1'),
    ('Inet/Settings', 'ooInetHTTPProxyPort', '9'),
    ('Inet/Settings', 'ooInetHTTPSProxyName', '127.0.0.1'),
    ('Inet/Settings', 'ooInetHTTPSProxyPort', '9'),
    ('Inet/Settings', 'ooInetFTPProxyName', '127.0.0.1'),
    ('Inet/Settings', 'ooInetFTPProxyPort', '9'),
]


def write_profile(folder: str) -> None:
    os.makedirs(os.path.join(folder, 'user'))
    with open(os.path.join(folder, 'user', 'registrymodifications.xcu'), 'w') as f:
        f.write(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<oor:items xmlns:oor="http://openoffice.org/2001/registry">\n'
        )
        for path, name, value in OPTIONS:
            f.write(
                f'<item oor:path="/org.openoffice.{path}"><prop oor:name="{name}" '
                f'oor:op="fuse"><value>{value}</value></prop></item>\n'
            )
        f.write('</oor:items>\n')


def check_relations(data: bytes) -> None:
    if b'<!DOCTYPE' in data.replace(b'\0', b''):
        raise ValueError(LINKED)
    for relation in ElementTree.fromstring(data):
        kind = relation.get('Type', '').split('/')[-1]
        outside = relation.get('TargetMode', '').strip().lower() == 'external'
        if kind == 'aFChunk' or outside and kind not in ('hyperlink', 'attachedTemplate'):
            raise ValueError(LINKED)


def check_svg(data: bytes) -> None:
    text = data.replace(b'\0', b'')
    if re.search(rb'[<:]svg[\s>]', text) and re.search(rb'[<:]image\b|<!ENTITY', text):
        raise ValueError(LINKED)


def check_links(name: str) -> None:
    """The libreoffice options do not stop links in docx and in svg pictures."""
    try:
        with zipfile.ZipFile(name) as z:
            if sum(info.file_size for info in z.infolist()) > MAX_UNPACKED:
                raise ValueError(f'{os.path.basename(name)} is too big when unpacked')
            for info in z.infolist():
                data = z.read(info)
                if info.filename.lower().endswith('.rels'):
                    check_relations(data)
                check_svg(data)
    except (
        zipfile.BadZipFile,
        ElementTree.ParseError,
        RuntimeError,
        NotImplementedError,
        EOFError,
        OSError,
        zlib.error,
    ):
        raise damaged(name)


def office_to_pdf(name: str, outdir: str) -> str:
    with open(name, 'rb') as f:
        if f.read(2) == b'PK':
            check_links(name)
    profile = os.path.join(os.path.abspath(outdir), 'profile')
    write_profile(profile)
    run_program(
        [
            'soffice',
            f'-env:UserInstallation=file://{profile}',
            '--headless',
            '--norestore',
            '--convert-to',
            'pdf',
            '--outdir',
            outdir,
            name,
        ],
        name,
        seconds=settings.OFFICE_SECONDS,
    )
    output = os.path.join(outdir, os.path.splitext(os.path.basename(name))[0] + '.pdf')
    # soffice says ok also when it could not read the file
    if not os.path.exists(output):
        raise damaged(name)
    open_pdf(output)
    return output
