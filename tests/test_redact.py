import re
import subprocess
import sys
from io import BytesIO

import fitz
import pikepdf
import pytest
from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas

from paperkit import tools

module = sys.modules['paperkit.tools.redact']

SECRET = 'Wintermute'
MM = 25.4 / 72
# the word in the page of make_page, and the same in the other corners
BOX = (95, 88, 75, 18)


def box(number=1, area=BOX):
    return ','.join([str(number)] + [f'{value * MM:.3f}' for value in area])


def make_page(path, draw=None, word=SECRET):
    c = canvas.Canvas(str(path), pagesize=(400, 400), pageCompression=0)
    c.drawString(50, 300, 'Dear ')
    c.drawString(100, 300, word)
    c.drawString(200, 300, 'Good morning')
    if draw:
        draw(c)
    c.showPage()
    c.drawString(50, 300, 'Second page')
    c.save()
    return str(path)


def changed(path, change):
    with pikepdf.open(path, allow_overwriting_input=True) as pdf:
        change(pdf)
        pdf.save(path)
    return path


def redact(tmpdir, source, boxes=None):
    out = str(tmpdir.join('out.pdf'))
    tools.redact(source, out, boxes or box())
    return out


def read(path, *options):
    return subprocess.run(
        ['pdftotext', *options, path, '-'], stdout=subprocess.PIPE
    ).stdout.decode()


def everything(path):
    """All strings and unpacked streams of the file, in one text."""
    with open(path, 'rb') as f:
        found = [f.read()]
    with pikepdf.open(path) as pdf:
        for thing in list(pdf.objects):
            if isinstance(thing, pikepdf.Stream):
                # text can be in pieces, like [(Win) -20 (termute)] TJ
                jpeg = '/Filter' in thing and thing.Filter == '/DCTDecode'
                data = thing.read_raw_bytes() if jpeg else thing.read_bytes()
                found += [data, re.sub(rb'\)[^()]*\(', b'', data)]
            found.append(thing.unparse(resolved=True))
            found += [str(value).encode() for value in strings(thing)]
    return b'\n'.join(found).decode('latin-1').replace('\x00', '')


def strings(thing):
    if isinstance(thing, pikepdf.String):
        yield thing
    elif isinstance(thing, pikepdf.Array):
        for value in thing:
            yield from strings(value)
    elif isinstance(thing, (pikepdf.Dictionary, pikepdf.Stream)):
        for key in thing.keys():
            if key != '/Parent' and not getattr(thing[key], 'is_indirect', False):
                yield from strings(thing[key])


def colors(path, area, number=1):
    png = subprocess.run(
        ['pdftoppm', '-png', '-r', '72', '-cropbox', '-f', str(number), '-l', str(number), path],
        stdout=subprocess.PIPE,
    ).stdout
    x, y, width, height = area
    picture = Image.open(BytesIO(png)).convert('RGB')
    return {
        color
        for _, color in picture.crop((x + 2, y + 2, x + width - 2, y + height - 2)).getcolors(
            100000
        )
    }


def test_secret_is_seen_before(tmpdir):
    assert SECRET in everything(make_page(tmpdir.join('a.pdf')))


def test_text_is_gone(tmpdir):
    out = redact(tmpdir, make_page(tmpdir.join('a.pdf')))
    assert SECRET not in everything(out)
    text = read(out)
    assert 'Dear' in text and 'Good morning' in text and 'Second page' in text
    assert colors(out, BOX) == {(0, 0, 0)}


def test_only_the_letters_under_the_box(tmpdir):
    out = redact(
        tmpdir, make_page(tmpdir.join('a.pdf'), word='4111222233334444'), box(area=(95, 88, 60, 18))
    )
    assert '41112222' not in read(out)
    assert '4444' in read(out)


@pytest.mark.parametrize('turn', [0, 90, 180, 270])
def test_turned_and_cropped_page(tmpdir, turn):
    def turn_page(pdf):
        page = pdf.pages[0]
        page.Rotate = turn
        page.CropBox = [40, 60, 380, 390]

    source = changed(make_page(tmpdir.join('a.pdf')), turn_page)
    # text is at x 100 to 160, y 300 on a page that now is 340 wide and 330 high
    x, y, width, height = 55, 74, 72, 20
    area = {
        0: (x, y, width, height),
        90: (330 - y - height, x, height, width),
        180: (340 - x - width, 330 - y - height, width, height),
        270: (y, 340 - x - width, height, width),
    }[turn]
    assert len(colors(source, area)) > 1
    out = redact(tmpdir, source, box(area=area))
    assert SECRET not in everything(out)
    assert 'Good morning' in read(out)
    assert colors(out, area) == {(0, 0, 0)}


def test_picture_is_cut(tmpdir):
    photo = str(tmpdir.join('photo.png'))
    image = Image.new('RGB', (300, 150), (250, 250, 250))
    ImageDraw.Draw(image).rectangle((100, 50, 200, 100), fill=(200, 10, 10))
    image.save(photo)
    source = make_page(tmpdir.join('a.pdf'), lambda c: c.drawImage(photo, 50, 100, 300, 150))

    def share_list(pdf):
        # some programs give all pages the same list of pictures
        pdf.pages[1].Resources = pdf.make_indirect(pdf.pages[0].Resources)

    source = changed(source, share_list)
    out = redact(tmpdir, source, box(area=(140, 195, 120, 60)))
    with pikepdf.open(out) as pdf:
        pictures = [
            pikepdf.PdfImage(thing).as_pil_image().convert('RGB')
            for thing in list(pdf.objects)
            if isinstance(thing, pikepdf.Stream) and thing.get('/Subtype') == '/Image'
        ]
    assert len(pictures) == 1
    assert (200, 10, 10) not in {color for _, color in pictures[0].getcolors(100000)}
    assert 'Good morning' in read(out)


def draw_path(c):
    c.setStrokeColorRGB(0.9, 0.1, 0.1)
    c.bezier(100, 305, 120, 340, 130, 280, 160, 305)


def draw_inline(c):
    c._code.append('q 40 0 0 10 110 302 cm BI /W 4 /H 1 /BPC 8 /CS /G ID QQQQ\nEI Q')


@pytest.mark.parametrize('draw', [draw_path, draw_inline])
def test_page_becomes_a_picture(tmpdir, draw):
    out = redact(tmpdir, make_page(tmpdir.join('a.pdf'), draw))
    assert SECRET not in everything(out)
    assert 'Good morning' not in read(out)
    assert 'Second page' in read(out)
    # jpeg is never really black
    assert max(max(color) for color in colors(out, BOX)) < 40
    assert len(colors(out, (200, 80, 100, 30))) > 1


def test_table_lines_are_no_drawing(tmpdir):
    def draw(c):
        c.line(20, 297, 380, 297)
        c.rect(20, 290, 360, 30)

    assert 'Good morning' in read(redact(tmpdir, make_page(tmpdir.join('a.pdf'), draw)))


def test_hidden_copies(tmpdir):
    def hide(pdf):
        page = pdf.pages[0]
        data = page.Contents.read_bytes().replace(
            b'BT', f'/Span << /ActualText ({SECRET}) >> BDC /Span /Mark BDC BT'.encode(), 1
        )
        page.Contents = pikepdf.Stream(pdf, data.replace(b' ET', b' ET EMC EMC', 1))
        page.Resources.Properties = pikepdf.Dictionary(Mark=pikepdf.Dictionary(ActualText=SECRET))
        page.Thumb = pikepdf.Stream(pdf, SECRET.encode())
        pdf.Root.StructTreeRoot = pikepdf.Dictionary(
            Type=pikepdf.Name.StructTreeRoot, K=pikepdf.Dictionary(Alt=SECRET)
        )
        pdf.Root.Outlines = pdf.make_indirect(pikepdf.Dictionary())
        pdf.Root.Outlines.First = pdf.Root.Outlines.Last = pdf.make_indirect(
            pikepdf.Dictionary(Title=SECRET, Parent=pdf.Root.Outlines)
        )
        pdf.trailer.Info = pdf.make_indirect(pikepdf.Dictionary(Title=SECRET))
        pdf.Root.Metadata = pikepdf.Stream(pdf, f'<x>{SECRET}</x>'.encode())

    source = changed(make_page(tmpdir.join('a.pdf')), hide)
    assert everything(source).count(SECRET) > 8
    assert SECRET not in everything(redact(tmpdir, source))


def test_old_version_of_the_file(tmpdir):
    source = make_page(tmpdir.join('a.pdf'))
    doc = fitz.open(source)
    doc[0].add_redact_annot(fitz.Rect(98, 85, 165, 106))
    doc[0].apply_redactions()
    doc.saveIncr()
    doc.close()
    assert SECRET not in read(source)
    with open(source, 'rb') as f:
        assert SECRET.encode() in f.read()
    assert SECRET not in everything(redact(tmpdir, source))


def test_notes_and_form_fields(tmpdir):
    def add(pdf):
        page = pdf.pages[0]
        rect = [100, 298, 160, 312]
        field = pdf.make_indirect(pikepdf.Dictionary(T='name', V=SECRET, FT=pikepdf.Name.Tx))
        other = pdf.make_indirect(pikepdf.Dictionary(T='city', V='Bremen', FT=pikepdf.Name.Tx))
        group = pdf.make_indirect(pikepdf.Dictionary(T='person', Kids=[field, other]))
        field.Parent = other.Parent = group
        widget = pdf.make_indirect(
            pikepdf.Dictionary(
                Subtype=pikepdf.Name.Widget,
                Rect=rect,
                Parent=field,
                AP=pikepdf.Dictionary(N=pikepdf.Stream(pdf, SECRET.encode())),
            )
        )
        field.Kids = pikepdf.Array([widget])
        other.Subtype, other.Rect = pikepdf.Name.Widget, pikepdf.Array([10, 10, 90, 30])
        note = pdf.make_indirect(
            pikepdf.Dictionary(Subtype=pikepdf.Name.Highlight, Rect=rect, Contents=SECRET)
        )
        note.Popup = pdf.make_indirect(
            pikepdf.Dictionary(
                Subtype=pikepdf.Name.Popup, Rect=[300, 10, 380, 50], Parent=note, Contents=SECRET
            )
        )
        answer = pdf.make_indirect(
            pikepdf.Dictionary(
                Subtype=pikepdf.Name.Text, Rect=[300, 60, 310, 70], IRT=note, Contents=SECRET
            )
        )
        link = pikepdf.Dictionary(
            Subtype=pikepdf.Name.Link,
            Rect=rect,
            A=pikepdf.Dictionary(S=pikepdf.Name.URI, URI=SECRET),
        )
        page.Annots = pikepdf.Array([widget, other, note, note.Popup, answer, link])
        pdf.Root.AcroForm = pikepdf.Dictionary(Fields=[group], XFA=SECRET)

    source = changed(make_page(tmpdir.join('a.pdf')), add)
    out = redact(tmpdir, source)
    assert SECRET not in everything(out)
    assert 'Bremen' in everything(out)


def test_scan_with_hidden_text(tmpdir):
    def draw(c):
        text = c.beginText(110, 300)
        text.setTextRenderMode(3)
        text.textOut(SECRET)
        c.drawText(text)

    assert SECRET not in everything(redact(tmpdir, make_page(tmpdir.join('a.pdf'), draw)))


@pytest.mark.parametrize(
    'text',
    [
        '',
        ';',
        '1,2,3',
        '3,1,1,9,9',
        '0,1,1,9,9',
        '1,1,1,0,9',
        'x,1,1,9,9',
        '1,1,1,-5,9',
        '1,nan,1,9,9',
        '1,1,1,inf,9',
        '1,1,1,9,1e99',
    ],
)
def test_bad_boxes(tmpdir, text):
    with pytest.raises(ValueError):
        tools.redact(make_page(tmpdir.join('a.pdf')), str(tmpdir.join('out.pdf')), text)


def test_hidden_layer(tmpdir):
    def hide(pdf):
        page = pdf.pages[0]
        layer = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name='old'))
        page.Resources.Properties = pikepdf.Dictionary(Old=layer)
        page.Contents = pikepdf.Stream(pdf, b'/OC /Old BDC ' + page.Contents.read_bytes() + b' EMC')
        pdf.Root.OCProperties = pikepdf.Dictionary(
            OCGs=[layer], D=pikepdf.Dictionary(Order=[layer], OFF=[layer])
        )

    assert SECRET not in everything(redact(tmpdir, changed(make_page(tmpdir.join('a.pdf')), hide)))


def test_result_is_checked(tmpdir, monkeypatch):
    monkeypatch.setattr(fitz.Page, 'apply_redactions', lambda self, images: None)
    out = redact(tmpdir, make_page(tmpdir.join('a.pdf')))
    assert SECRET not in everything(out)
    assert 'Good morning' not in read(out)
    assert 'Second page' in read(out)


def test_no_result_when_text_stays(tmpdir, monkeypatch):
    monkeypatch.setattr(module, 'find_text', lambda name, boxes: {1})
    with pytest.raises(ValueError, match='still there'):
        redact(tmpdir, make_page(tmpdir.join('a.pdf')))
    assert not tmpdir.join('out.pdf').check()
    assert [f.basename for f in tmpdir.listdir()] == ['a.pdf']
