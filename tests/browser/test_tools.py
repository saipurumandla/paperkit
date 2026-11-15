import zipfile

import fitz
import pytest
from helpers import make_pdf, widths
from openpyxl import load_workbook
from playwright.sync_api import expect
from pypdf import PdfReader
from reportlab.pdfgen import canvas

PAGES = [300, 310, 320, 330]
RENT = 'The rent is 950 euro per month.'


def make_text(path, pages):
    c = canvas.Canvas(str(path))
    for text in pages:
        c.drawString(72, 700, text)
        c.showPage()
    c.save()
    return path


def save(download, folder):
    path = folder / download.suggested_filename
    download.save_as(path)
    return path


def press(page, folder):
    with page.expect_download() as download:
        page.locator('form .main').click()
    return save(download.value, folder)


def finish(page, folder):
    """Sends the form, waits for the job and takes its file."""
    page.locator('form .main').click()
    page.wait_for_url('**/job/*')
    with page.expect_download() as download:
        page.locator('a.button').click(timeout=60_000)
    return save(download.value, folder)


def test_find_a_tool(page):
    page.goto('/')
    page.keyboard.press('/')
    page.keyboard.type('shrink')
    expect(page.locator('.tools li:visible')).to_have_count(1)
    page.keyboard.press('Enter')
    page.wait_for_url('**/compress')


def test_merge_stays_in_the_browser(page, tmp_path):
    sent = []
    page.on('request', lambda request: sent.append(request.method))
    page.goto('/merge')
    names = [make_pdf(tmp_path / 'b.pdf', [200]), make_pdf(tmp_path / 'a.pdf', [300, 400])]
    page.set_input_files('#files', names)
    expect(page.locator('form .main')).to_have_text('Merge 2 files')
    assert widths(press(page, tmp_path)) == [300, 400, 200]
    assert 'POST' not in sent


def test_split(page, tmp_path):
    page.goto('/split')
    page.set_input_files('#files', make_pdf(tmp_path / 'a.pdf', PAGES))
    page.get_by_label('Pages in each new file').fill('2')
    with zipfile.ZipFile(press(page, tmp_path)) as z:
        assert len(z.namelist()) == 2


def test_rotate_one_page(page, tmp_path):
    page.goto('/rotate')
    page.set_input_files('#files', make_pdf(tmp_path / 'a.pdf', PAGES))
    page.locator('#thumbs li').nth(1).click()
    expect(page.get_by_label('Only these pages')).to_have_value('2')
    pages = PdfReader(press(page, tmp_path)).pages
    assert [p.rotation for p in pages] == [0, 90, 0, 0]


def test_remove_pages(page, tmp_path):
    page.goto('/remove')
    page.set_input_files('#files', make_pdf(tmp_path / 'a.pdf', PAGES))
    page.locator('#thumbs li').nth(0).click()
    page.locator('#thumbs li').nth(2).click()
    expect(page.locator('form .main')).to_have_text('Remove 2 pages')
    assert widths(press(page, tmp_path)) == [310, 330]


def test_move_a_page(page, tmp_path):
    page.goto('/reorder')
    page.set_input_files('#files', make_pdf(tmp_path / 'a.pdf', PAGES))
    page.locator('#thumbs li').nth(0).get_by_role('button').last.click()
    assert widths(press(page, tmp_path)) == [310, 300, 320, 330]


def test_redact(page, tmp_path):
    page.goto('/redact')
    page.set_input_files('#files', make_text(tmp_path / 'a.pdf', [RENT, 'Pay 950 today']))
    page.get_by_label('Text to look for').fill('950')
    page.get_by_role('button', name='Find and cover').click()
    expect(page.locator('form .main')).to_have_text('Redact 2 places')
    with fitz.open(press(page, tmp_path)) as pdf:
        text = ''.join(p.get_text() for p in pdf)
    assert '950' not in text
    assert 'euro per month' in text


def test_draw_a_signature(page, tmp_path):
    page.goto('/sign')
    page.set_input_files('#files', make_pdf(tmp_path / 'a.pdf', [300]))
    expect(page.locator('form .main')).to_be_disabled()
    pad = page.locator('#pad').bounding_box()
    page.mouse.move(pad['x'] + 30, pad['y'] + 60)
    page.mouse.down()
    page.mouse.move(pad['x'] + 150, pad['y'] + 30, steps=8)
    page.mouse.up()
    with fitz.open(press(page, tmp_path)) as pdf:
        assert pdf[0].get_images()


def test_last_files(page, tmp_path):
    page.goto('/pdf-to-jpg')
    page.set_input_files('#files', make_pdf(tmp_path / 'a.pdf', PAGES))
    with zipfile.ZipFile(finish(page, tmp_path)) as z:
        assert len(z.namelist()) == 4
    page.goto('/')
    expect(page.locator('#last')).to_contain_text('a.pdf')


def test_workflow(page, tmp_path):
    page.goto('/workflow')
    page.set_input_files('#files', make_pdf(tmp_path / 'a.pdf', PAGES))
    for tool, option in (('remove', '1'), ('rotate', '2')):
        page.get_by_label('Next step').select_option(tool)
        page.get_by_role('button', name='Add', exact=True).click()
        page.locator('#steps input').last.fill(option)
    path = finish(page, tmp_path)
    assert widths(path) == PAGES[1:]
    assert [p.rotation for p in PdfReader(path).pages] == [0, 90, 0]


def test_tables(page, tmp_path):
    c = canvas.Canvas(str(tmp_path / 'a.pdf'))
    c.grid([72, 200, 300], [700, 680, 660])
    for x, y, text in ((80, 685, 'Item'), (210, 685, 'Price'), (80, 665, 'Lamp'), (210, 665, '19')):
        c.drawString(x, y, text)
    c.save()
    page.goto('/tables')
    page.set_input_files('#files', tmp_path / 'a.pdf')
    page.locator('form .main').click()
    expect(page.get_by_role('heading', name='1 table found')).to_be_visible(timeout=60_000)
    sheet = load_workbook(press(page, tmp_path)).active
    assert [[cell.value for cell in row] for row in sheet] == [['Item', 'Price'], ['Lamp', 19]]


def test_wrong_pages(page, tmp_path):
    page.goto('/remove')
    page.set_input_files('#files', make_pdf(tmp_path / 'a.pdf', PAGES))
    page.get_by_label('Pages to remove').fill('9')
    page.locator('form .main').click()
    expect(page.locator('.error')).to_contain_text('9')


def test_ask(page, fake, tmp_path):
    fake.models = ['qwen2.5:7b']
    quote = {'page': 2, 'words': RENT}
    fake.reply = lambda question: {'text': '950 euro', 'quotes': [quote], 'found': True}
    page.goto('/ask')
    page.set_input_files('#files', make_text(tmp_path / 'a.pdf', ['Lease', RENT]))
    page.get_by_label('Your question').fill('How much is the rent?')
    page.locator('form .main').click()
    expect(page.locator('.answer')).to_contain_text('950 euro', timeout=60_000)
    expect(page.locator('figure .quote').first).to_be_visible()


def test_ask_without_a_model(page, fake):
    fake.models = []
    page.goto('/ask')
    expect(page.get_by_text('ollama pull qwen2.5:7b')).to_be_visible()
    expect(page.locator('form .main')).to_be_disabled()


@pytest.mark.parametrize('width', [375, 1280])
@pytest.mark.parametrize('theme', ['light', 'dark'])
def test_every_page_fits(page, width, theme):
    page.set_viewport_size({'width': width, 'height': 800})
    page.emulate_media(color_scheme=theme)
    page.goto('/')
    links = page.locator('.tools a').evaluate_all('links => links.map(link => link.pathname)')
    assert len(links) == 39
    for link in ['/', *links]:
        page.goto(link)
        wide = page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
        assert wide <= 0, link
