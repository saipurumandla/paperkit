import os
import shutil
import time
import zipfile

import pytest
from PIL import Image

from paperkit import settings, tools
from paperkit.tools import common, office

needs_office = pytest.mark.skipif(not shutil.which('soffice'),
                                  reason='libreoffice is not installed')

CONTENT = '''<?xml version="1.0" encoding="UTF-8"?>
<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"
 xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"
 xmlns:xlink="http://www.w3.org/1999/xlink" office:version="1.2">
<office:body><office:text><text:p>hello {}</text:p></office:text></office:body>
</office:document-content>'''
MANIFEST = '''<?xml version="1.0" encoding="UTF-8"?>
<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0">
{}</manifest:manifest>'''
ENTRY = '<manifest:file-entry manifest:full-path="{}" manifest:media-type="{}"/>\n'
PICTURE = ('<draw:frame svg:width="5cm" svg:height="5cm" text:anchor-type="as-char">'
           '<draw:image xlink:href="{}" xlink:type="simple"/></draw:frame>')


def make_odt(path, body='', pictures=()):
    with zipfile.ZipFile(str(path), 'w') as z:
        z.writestr('mimetype', 'application/vnd.oasis.opendocument.text')
        z.writestr('content.xml', CONTENT.format(body))
        entries = ENTRY.format('/', 'application/vnd.oasis.opendocument.text')
        entries += ENTRY.format('content.xml', 'text/xml')
        for picture in pictures:
            z.write(str(picture), 'Pictures/' + picture.basename)
            entries += ENTRY.format('Pictures/' + picture.basename, 'image/png')
        z.writestr('META-INF/manifest.xml', MANIFEST.format(entries))
    return str(path)


def count_images(pdf, outdir):
    try:
        return len(tools.extract_images(pdf, str(outdir)))
    except ValueError:
        return 0


@needs_office
def test_letter(tmpdir):
    out = tools.office_to_pdf(make_odt(tmpdir.join('a.odt')), str(tmpdir.join('out')))
    assert common.open_pdf(out).getNumPages() == 1


@needs_office
def test_linked_picture_stays_out(tmpdir):
    picture = tmpdir.join('secret.png')
    Image.new('RGB', (50, 50), 'red').save(str(picture))
    inside = make_odt(tmpdir.join('a.odt'), PICTURE.format('Pictures/secret.png'), [picture])
    linked = make_odt(tmpdir.join('b.odt'), PICTURE.format(f'file://{picture}'))
    out = tools.office_to_pdf(inside, str(tmpdir.join('out1')))
    assert count_images(out, tmpdir.join('images1')) == 1
    out = tools.office_to_pdf(linked, str(tmpdir.join('out2')))
    assert count_images(out, tmpdir.join('images2')) == 0


@needs_office
def test_zip_that_is_no_document(tmpdir):
    with zipfile.ZipFile(str(tmpdir.join('a.zip')), 'w') as z:
        z.writestr('a.txt', 'hello')
    with pytest.raises(ValueError):
        tools.office_to_pdf(str(tmpdir.join('a.zip')), str(tmpdir.join('out')))


RELATION = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/{}" Target="file:///etc/a.png" TargetMode="External"/></Relationships>')
SVG = '<svg xmlns="http://www.w3.org/2000/svg"><image href="/etc/a.png"/></svg>'


@pytest.mark.parametrize('name,data', [
    ('word/_rels/document.xml.rels', RELATION.format('image')),
    ('word/_rels/document.xml.rels', '<!DOCTYPE a []>' + RELATION.format('hyperlink')),
    ('Pictures/a.png', SVG),
    ('Pictures/a.png', SVG.encode('utf-16')),
])
def test_refuse_links_to_other_files(tmpdir, name, data):
    with zipfile.ZipFile(str(tmpdir.join('a.docx')), 'w') as z:
        z.writestr(name, data)
    with pytest.raises(ValueError) as e:
        tools.office_to_pdf(str(tmpdir.join('a.docx')), str(tmpdir.join('out')))
    assert 'from another place' in str(e.value)


def test_normal_links_are_fine():
    office.check_relations(RELATION.format('hyperlink').encode())


def test_refuse_zip_bomb(tmpdir, monkeypatch):
    monkeypatch.setattr(office, 'MAX_UNPACKED', 1000)
    with zipfile.ZipFile(str(tmpdir.join('a.docx')), 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('a.xml', ' ' * 2000)
    with pytest.raises(ValueError) as e:
        tools.office_to_pdf(str(tmpdir.join('a.docx')), str(tmpdir.join('out')))
    assert 'too big when unpacked' in str(e.value)


def is_running(pid):
    try:
        with open(f'/proc/{pid}/stat') as f:
            return f.read().split()[2] != 'Z'
    except FileNotFoundError:
        return False


def test_time_limit_stops_the_child_too(tmpdir, monkeypatch):
    fake = tmpdir.mkdir('bin').join('soffice')
    fake.write(f'#!/bin/sh\nsleep 30 &\necho $! > {tmpdir}/pid\nwait\n')
    fake.chmod(0o755)
    monkeypatch.setenv('PATH', f'{fake.dirname}:{os.environ["PATH"]}')
    monkeypatch.setattr(settings, 'OFFICE_SECONDS', 1)
    with pytest.raises(ValueError) as e:
        tools.office_to_pdf(make_odt(tmpdir.join('a.odt')), str(tmpdir.join('out')))
    assert 'takes too long' in str(e.value)
    time.sleep(0.5)
    assert not is_running(int(tmpdir.join('pid').read()))
