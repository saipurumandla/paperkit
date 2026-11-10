import os
import re
import time
import zipfile
from io import BytesIO

import pytest
from helpers import make_pdf, widths
from PIL import Image
from pypdf import PdfReader

from paperkit import cleaner, settings
from paperkit.catalog import TOOLS


@pytest.fixture
def three(tmpdir):
    with open(make_pdf(tmpdir.join('three.pdf'), [101, 102, 103]), 'rb') as f:
        return f.read()


def send(client, url, files, **fields):
    files = [('files', (name, data)) for name, data in files]
    return client.post(url, data=fields, files=files)


@pytest.mark.parametrize(
    'url',
    [
        '/',
        '/merge',
        '/split',
        '/rotate',
        '/remove',
        '/reorder',
        '/crop',
        '/images-to-pdf',
        '/extract-images',
        '/compress',
        '/repair',
        '/watermark',
        '/page-numbers',
        '/bates',
        '/password',
        '/unlock',
        '/hidden-data',
        '/web-page',
        '/pdf-to-jpg',
        '/office',
        '/ocr',
        '/straighten',
        '/blank',
    ],
)
def test_pages_open(client, url):
    assert client.get(url).status_code == 200
    assert client.head(url).status_code == 200


def test_merge_sorts_by_number_in_name(client, tmpdir, three):
    with open(make_pdf(tmpdir.join('one.pdf'), [201]), 'rb') as f:
        one = f.read()
    r = send(client, '/merge', [('scan10.pdf', three), ('scan2.pdf', one)])
    assert r.status_code == 200
    assert 'merged.pdf' in r.headers['Content-Disposition']
    assert widths(BytesIO(r.content)) == [201, 101, 102, 103]


def test_merge_one_file(client, three):
    r = send(client, '/merge', [('a.pdf', three)])
    assert r.status_code == 400
    assert b'at least 2 files' in r.content


def test_split_gives_zip(client, three):
    r = send(client, '/split', [('../bills.pdf', three)], pages='2')
    z = zipfile.ZipFile(BytesIO(r.content))
    assert z.namelist() == ['bills-1.pdf', 'bills-2.pdf']
    assert widths(BytesIO(z.read('bills-2.pdf'))) == [103]


def test_rotate(client, three):
    r = send(client, '/rotate', [('a.pdf', three)], angle='90', pages='2')
    pages = PdfReader(BytesIO(r.content)).pages
    assert [p.get('/Rotate', 0) for p in pages] == [0, 90, 0]


def test_remove(client, three):
    r = send(client, '/remove', [('a.pdf', three)], pages='1-2')
    assert widths(BytesIO(r.content)) == [103]


def test_reorder(client, three):
    r = send(client, '/reorder', [('a.pdf', three)], order='3,1-2')
    assert widths(BytesIO(r.content)) == [103, 101, 102]


def test_crop(client, three):
    r = send(client, '/crop', [('a.pdf', three)], left='10', top='5,5', pages='2')
    boxes = [p.cropbox for p in PdfReader(BytesIO(r.content)).pages]
    assert [round(float(box[0]), 1) for box in boxes] == [0, 28.3, 0]
    assert round(float(boxes[1][3]), 1) == 384.4


def test_images_to_pdf(client, three):
    image = BytesIO()
    Image.new('RGB', (150, 300)).save(image, 'JPEG')
    r = send(client, '/images-to-pdf', [('a.jpg', image.getvalue())])
    assert widths(BytesIO(r.content)) == [72]
    r = send(client, '/images-to-pdf', [('a.jpg', three)])
    assert b'a.jpg is not a jpg or png image' in r.content


@pytest.mark.parametrize(
    'url,fields',
    [
        ('/split', {'pages': '0'}),
        ('/split', {'pages': 'two'}),
        ('/rotate', {'angle': '45'}),
        ('/rotate', {'angle': ''}),
        ('/remove', {'pages': ''}),
        ('/remove', {'pages': '9'}),
        ('/crop', {'top': 'x'}),
        ('/crop', {'top': 'nan'}),
        ('/crop', {'top': '0'}),
        ('/watermark', {'text': ' ', 'opacity': '30'}),
        ('/watermark', {'text': 'x', 'opacity': 'much'}),
        ('/page-numbers', {'place': 'top', 'style': 'x', 'first': '1', 'from_page': '1'}),
        ('/page-numbers', {'place': 'top', 'style': 'number', 'first': '1', 'from_page': ''}),
        ('/password', {'password': 'blue7', 'repeat': 'blue8'}),
    ],
)
def test_wrong_options(client, three, url, fields):
    r = send(client, url, [('a.pdf', three)], **fields)
    assert r.status_code == 400
    assert b'class="error"' in r.content


def test_password_is_not_sent_back(client, three):
    r = send(client, '/password', [('a.pdf', three)], password='blue7', repeat='blue8')
    assert b'blue7' not in r.content
    r = send(client, '/password', [('a.pdf', three)], password='blue7', repeat='blue7')
    assert PdfReader(BytesIO(r.content)).is_encrypted


def test_unlock(client, three):
    locked = send(client, '/password', [('a.pdf', three)], password='blue7', repeat='blue7').content
    r = send(client, '/unlock', [('a.pdf', locked)], password='blue8')
    assert r.status_code == 400
    assert b'password is wrong' in r.content
    assert b'blue8' not in r.content
    r = send(client, '/unlock', [('a.pdf', locked)], password='blue7')
    assert widths(BytesIO(r.content)) == [101, 102, 103]


def test_page_numbers(client, three):
    r = send(
        client,
        '/page-numbers',
        [('a.pdf', three)],
        place='top',
        style='total',
        first='1',
        from_page='2',
    )
    assert widths(BytesIO(r.content)) == [101, 102, 103]


def test_bates(client, three):
    r = send(
        client,
        '/bates',
        [('b.pdf', three), ('a.pdf', three), ('x/../A.pdf', three)],
        prefix='AB-',
        first='7',
        digits='4',
        place='top',
    )
    z = zipfile.ZipFile(BytesIO(r.content))
    assert z.namelist() == ['a.pdf', 'b.pdf', 'x_.._A.pdf']
    assert widths(BytesIO(z.read('b.pdf'))) == [101, 102, 103]


def test_hidden_data(client, three):
    assert b'anonymous' in three
    r = send(client, '/hidden-data', [('a.pdf', three)])
    assert widths(BytesIO(r.content)) == [101, 102, 103]
    assert b'anonymous' not in r.content


def test_look_for_hidden_data(client, three):
    r = send(client, '/hidden-data/look', [('a.pdf', three)])
    found = r.json()['found']
    assert ['Author', 'anonymous'] in found
    r = send(client, '/hidden-data/look', [('a.pdf', b'hello')])
    assert r.json() == {'error': 'a.pdf is not a pdf file'}


def test_no_file(client):
    # a browser sends an empty name when nothing is chosen
    body = (
        b'--x\r\nContent-Disposition: form-data; name="files"; filename=""\r\n'
        b'Content-Type: application/octet-stream\r\n\r\n\r\n--x--\r\n'
    )
    r = client.post(
        '/split', content=body, headers={'Content-Type': 'multipart/form-data; boundary=x'}
    )
    assert r.status_code == 400
    assert 'choose a file first' in r.text
    assert client.post('/split', data={'pages': '1'}).status_code == 400


def test_error_shows_name_of_user(client, three):
    r = send(client, '/remove', [('<b>photo.pdf', b'\xff\xd8\xff')], pages='1')
    assert r.status_code == 400
    assert b'&lt;b&gt;photo.pdf is not a pdf file' in r.content
    r = send(client, '/remove', [('half.pdf', three[:400])], pages='1')
    assert b'half.pdf, the file is damaged' in r.content


def test_too_big(client, three, monkeypatch):
    monkeypatch.setattr(settings, 'MAX_MB', 0.001)
    r = send(client, '/split', [('a.pdf', three)], pages='1')
    assert r.status_code == 413
    r = client.get('/too-big')
    assert r.status_code == 413
    assert b'too big' in r.content


def test_old_files_are_deleted(tmpdir, monkeypatch):
    monkeypatch.setattr(settings, 'FOLDER', str(tmpdir))
    old_time = time.time() - 2 * cleaner.HOUR
    for name in ['paperkit-old', 'paperkit-new', 'other']:
        tmpdir.mkdir(name).join('a.pdf').write('x')
        if name != 'paperkit-new':
            os.utime(str(tmpdir.join(name)), (old_time, old_time))
    cleaner.delete_old_files()
    assert sorted(os.listdir(str(tmpdir))) == ['other', 'paperkit-new']


def test_thumbnails(client):
    assert b'id="thumbs"' in client.get('/rotate').content
    for url in ['/images-to-pdf', '/office', '/web-page']:
        assert b'pdf.min.js' not in client.get(url).content


def test_tool_page_links_all_tools(client):
    text = client.get('/hidden-data').text
    for tool in TOOLS.values():
        assert f'<a href="{tool.url}"' in text
    assert re.findall('<a href="(.*?)" aria-current="page">', text) == ['/hidden-data']
    assert 'id="menu"' not in client.get('/').text


def test_dark_colors_have_a_light_one(client):
    light = re.findall(r'^  (--\w+):', client.get('/static/style.css').text, re.M)
    dark = re.findall(r'^  (--\w+):', client.get('/static/dark.css').text, re.M)
    assert dark and set(dark) <= set(light)
    used = re.findall(r'var\((--\w+)\)', client.get('/static/style.css').text)
    assert set(used) == set(light)


def test_every_icon_is_in_the_file(client):
    pages = [client.get(address).text for address in ('/', '/merge', '/crop', '/workflow')]
    used = set(re.findall(r'icons\.svg#([\w-]+)', ''.join(pages)))
    icons = client.get('/static/feather/icons.svg').text
    assert used >= {'moon', 'monitor', 'arrow-up'}
    assert used <= set(re.findall(r'id="([\w-]+)"', icons))


def test_tools_that_stay_on_the_device(client):
    assert 'id="here" hidden' in client.get('/merge').text
    assert 'id="here"' not in client.get('/compress').text
    assert client.get('/').text.count('<em class="here">') == 3


def test_home_page_has_every_tool(client):
    text = client.get('/').text
    for tool in TOOLS.values():
        assert f'<li data-words="{tool.words}"><a href="{tool.url}">' in text
        assert tool.words == tool.words.lower() != ''
