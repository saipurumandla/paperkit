import pikepdf
import pytest
from helpers import make_pdf
from pikepdf import Array, Dictionary, Name, String
from reportlab.pdfgen.canvas import Canvas
from test_jobs import work
from test_ocr import make_scan
from test_pdfa import needs_vera

from paperkit.checks.accessibility import check_accessibility


def make_tagged(path, *parts):
    """Pairs of kind and other keys, like ('Figure', {'/Alt': 'a cat'})."""
    make_pdf(path, [201, 202])
    with pikepdf.open(str(path), allow_overwriting_input=True) as pdf:
        tags = [
            Dictionary({'/S': Name('/' + kind), '/Pg': pdf.pages[-1].obj, **more})
            for kind, more in parts
        ]
        pdf.Root.MarkInfo = Dictionary(Marked=True)
        pdf.Root.StructTreeRoot = pdf.make_indirect(
            Dictionary(Type=Name.StructTreeRoot, RoleMap=Dictionary(Photo=Name.Figure))
        )
        document = pdf.make_indirect(Dictionary(S=Name.Document, K=Array(tags)))
        pdf.Root.StructTreeRoot.K = document
        # a circle must not be a trap
        document.K.append(document)
        pdf.save(str(path))
    return str(path)


def results(path):
    return {finding.title: finding for finding in check_accessibility(path).findings}


def test_plain_file(tmpdir):
    found = results(make_pdf(tmpdir.join('a.pdf'), [201]))
    assert [title for title, one in found.items() if not one.good] == [
        'Title',
        'Language',
        'Structure',
    ]
    assert found['Text'].good and 'Pictures' not in found


def test_title_and_language(tmpdir):
    path = make_pdf(tmpdir.join('a.pdf'), [201])
    with pikepdf.open(path, allow_overwriting_input=True) as pdf:
        pdf.docinfo.Title = 'House rules'
        pdf.Root.Lang = String('en')
        pdf.save(path)
    found = results(path)
    assert not found['Title'].good and 'shows the file name' in found['Title'].text
    assert found['Language'].good
    with pikepdf.open(path, allow_overwriting_input=True) as pdf:
        pdf.Root.ViewerPreferences = Dictionary(DisplayDocTitle=True)
        pdf.save(path)
    assert results(path)['Title'].good


def test_scan(tmpdir):
    found = results(make_scan(tmpdir.join('a.pdf'), ['one', 'two'], printed=[2]))
    assert not found['Text'].good and found['Text'].pages


def test_pictures(tmpdir):
    path = make_tagged(
        tmpdir.join('a.pdf'),
        ('H1', {}),
        ('Figure', {'/Alt': String('a cat')}),
        ('Photo', {}),
        ('Figure', {'/Alt': String(' ')}),
    )
    pictures = results(path)['Pictures']
    assert (pictures.good, pictures.pages) == (False, [2])
    assert pictures.text.startswith('2 of 3 pictures')


@pytest.mark.parametrize(
    'kinds,good',
    [(['H1', 'H2', 'H2', 'H1'], True), (['H1', 'H3'], False), (['H2'], False), (['P'], False)],
)
def test_headings(tmpdir, kinds, good):
    path = make_tagged(tmpdir.join('a.pdf'), *[(kind, {}) for kind in kinds])
    assert results(path)['Headings'].good == good


def test_tables(tmpdir):
    def table(kind):
        row = Dictionary(S=Name.TR, K=Array([Dictionary(S=Name('/' + kind))]))
        return 'Table', {'/K': Array([row])}

    path = make_tagged(tmpdir.join('a.pdf'), table('TH'), table('TD'))
    assert results(path)['Tables'].text == '1 of 2 tables have no head cells.'


def test_form(tmpdir):
    path = str(tmpdir.join('a.pdf'))
    c = Canvas(path)
    c.drawString(60, 740, 'Form')
    c.acroForm.textfield(name='name', tooltip='Your name', x=60, y=700)
    c.acroForm.textfield(name='town', x=60, y=600)
    c.showPage()
    c.save()
    assert results(path)['Form fields'].text.startswith('1 of 2 fields')


def test_long_file(tmpdir):
    assert not results(make_pdf(tmpdir.join('a.pdf'), [201] * 21))['Bookmarks'].good


@needs_vera
def test_rules_of_verapdf(tmpdir):
    # uploads have no .pdf in the name
    report = check_accessibility(make_pdf(tmpdir.join('upload'), [201]))
    assert report.program.startswith('veraPDF') and 0 < report.broken < report.rules
    assert len(report.problems) == report.broken


def test_result_page(client, queue, tmpdir):
    with open(make_scan(tmpdir.join('a.pdf'), ['one']), 'rb') as f:
        r = client.post('/accessibility', files={'files': ('a.pdf', f)})
    work()
    page = client.get(r.url).text
    assert '4 things to repair' in page and '<span class="tab">1</span>' in page
    assert 'Only a person can say this' in page
    text = client.get(f'{r.url}/file').text
    assert text.startswith('BAD  Title: There is no title.') and 'Pages 1.' in text
