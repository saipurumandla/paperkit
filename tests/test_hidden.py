import pikepdf
import pytest
from helpers import make_pdf, widths
from pikepdf import Array, Dictionary, Name, Stream
from PIL import Image
from reportlab.pdfgen import canvas

from paperkit import tools
from paperkit.tools import hidden

EXIF = b'Exif\0\0MM\0*\0\0\0\x08\0\x01\x01\x0f\0\x02\0\0\0\x0csecretcam\0\0\0\0\0\0\0'
SECRETS = [
    'secretcam',
    'secretauthor',
    'secrettitle',
    'secretxmp',
    'secretfile',
    'secretscript',
    'secretopen',
    'secretname',
    'secretpiece',
    'secretold',
    'secretnote',
]
VISIBLE = ['please check', 'fieldname', 'value']


def note(pdf, kind, **keys):
    keys = {'/' + key: value for key, value in keys.items()}
    return pdf.make_indirect(
        Dictionary(
            dict(
                {'/Type': Name.Annot, '/Subtype': Name('/' + kind), '/Rect': Array([9, 9, 50, 50])},
                **keys,
            )
        )
    )


@pytest.fixture
def secret_pdf(tmpdir):
    photo, first, path = (str(tmpdir.join(name)) for name in ('a.jpg', 'b.pdf', 'secret.pdf'))
    Image.new('RGB', (80, 80), 'red').save(photo, exif=EXIF)
    page = canvas.Canvas(first)
    page.setAuthor('secretauthor')
    page.setTitle('secrettitle')
    page.drawImage(photo, 50, 50)
    page.showPage()
    page.save()
    pdf = pikepdf.open(first)
    script = Dictionary({'/S': Name.JavaScript, '/JS': 'secretscript'})
    attached = pdf.make_indirect(
        Dictionary(
            {
                '/Type': Name.Filespec,
                '/F': 'a.txt',
                '/EF': Dictionary({'/F': Stream(pdf, b'secretfile')}),
            }
        )
    )
    pdf.Root.Metadata = Stream(pdf, b'<x>secretxmp</x>')
    pdf.Root.OpenAction = Dictionary({'/S': Name.JavaScript, '/JS': 'secretopen'})
    pdf.Root.Names = Dictionary(
        {
            '/EmbeddedFiles': Dictionary({'/Names': Array(['a.txt', attached])}),
            '/JavaScript': Dictionary({'/Names': Array(['x', script])}),
        }
    )
    pdf.pages[0].PieceInfo = Dictionary({'/Word': Dictionary({'/Private': 'secretpiece'})})
    pdf.pages[0].Annots = Array(
        [
            note(pdf, 'Text', T='secretname', Contents='please check'),
            note(pdf, 'FileAttachment', FS=attached, Contents='secretnote'),
            note(pdf, 'Widget', FT=Name.Tx, T='fieldname', V='value'),
        ]
    )
    pdf.save(path, fix_metadata_version=False)
    with open(path, 'ab') as f:
        f.write(b'\n99 0 obj\n(secretold)\nendobj\n')
    return path


def everything(path):
    """All text in the file, also inside of streams and photos."""
    with open(path, 'rb') as f:
        text = f.read().decode('latin-1')
    for thing in hidden.all_objects(pikepdf.open(path)):
        values = [thing[key] for key in thing.keys()]
        text += ' '.join(str(value) for value in values if isinstance(value, pikepdf.String))
        photo = hidden.jpeg_bytes(thing)
        if photo:
            text += photo.decode('latin-1')
        elif isinstance(thing, Stream):
            text += thing.read_bytes().decode('latin-1')
    return text


def test_remove_hidden_data(tmpdir, secret_pdf):
    before = everything(secret_pdf)
    assert [word for word in SECRETS + VISIBLE if word not in before] == []
    out = str(tmpdir.join('out.pdf'))
    tools.remove_hidden_data(secret_pdf, out)
    after = everything(out)
    assert [word for word in SECRETS if word in after] == []
    assert [word for word in VISIBLE if word not in after] == []


def test_find_hidden_data(secret_pdf):
    found = dict(tools.find_hidden_data(secret_pdf))
    assert found['Author'] == 'secretauthor'
    assert found['Names in comments'] == 'secretname'
    assert found['Attached files'] == 'a.txt'
    assert found['Scripts'] == '2'
    assert found['Photos with camera data'] == '1'
    assert 'Photos with the place where they were taken' not in found
    assert len(found['Made on']) == len('2020-01-31 10:20')


def test_photo_with_place(tmpdir):
    photo, pdf = str(tmpdir.join('a.jpg')), str(tmpdir.join('a.pdf'))
    gps = (
        b'Exif\0\0MM\0*\0\0\0\x08\0\x01\x88\x25\0\x04\0\0\0\x01\0\0\0\x1a\0\0\0\0'
        b'\0\x01\0\x01\0\x02\0\0\0\x02N\0\0\0\0\0\0\0'
    )
    Image.new('RGB', (80, 80), 'red').save(photo, exif=gps)
    page = canvas.Canvas(pdf)
    page.drawImage(photo, 50, 50)
    page.save()
    found = dict(tools.find_hidden_data(pdf))
    assert found['Photos with the place where they were taken'] == '1'


def test_old_version_of_file(tmpdir):
    pdf = make_pdf(tmpdir.join('a.pdf'), [101])
    with open(pdf, 'rb') as f:
        table = f.read().rindex(b'xref\n0')
    with open(pdf, 'ab') as f:
        f.write(
            f'\n99 0 obj\n(new)\nendobj\nxref\n0 0\ntrailer\n<< /Root 4 0 R /Size 100 '
            f'/Prev {table} >>\nstartxref\n{table}\n%%EOF\n'.encode()
        )
    assert hidden.count_old_versions(pdf) == 1


def test_clean_file_has_nothing(tmpdir, secret_pdf):
    out = str(tmpdir.join('out.pdf'))
    tools.remove_hidden_data(secret_pdf, out)
    assert tools.find_hidden_data(out) == []


def test_photo_looks_the_same(tmpdir, secret_pdf):
    out = str(tmpdir.join('out.pdf'))
    tools.remove_hidden_data(secret_pdf, out)
    photo = tools.extract_images(out, str(tmpdir.join('images')))[0]
    assert Image.open(photo).size == (80, 80)
    assert Image.open(photo).getpixel((40, 40))[0] > 240


@pytest.mark.parametrize(
    'data',
    [
        b'',
        b'hello',
        b'\xff\xd8',
        b'\xff\xd8\xff',
        b'\xff\xd8\xff\xe1\0\0',
        b'\xff\xd8\xff\xe1\xff\xff1',
    ],
)
def test_broken_photo(data):
    parts, rest = hidden.split_jpeg(data)
    assert parts == []


def test_file_without_secrets(tmpdir):
    out = str(tmpdir.join('out.pdf'))
    tools.remove_hidden_data(make_pdf(tmpdir.join('a.pdf'), [101, 102]), out)
    assert widths(out) == [101, 102]


def test_not_a_pdf(tmpdir):
    tmpdir.join('a.pdf').write('hello')
    with pytest.raises(ValueError):
        tools.remove_hidden_data(str(tmpdir.join('a.pdf')), str(tmpdir.join('out.pdf')))
