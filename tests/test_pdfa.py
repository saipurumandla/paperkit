import os
import shutil

import fitz
import pikepdf
import pytest
from helpers import make_pdf, widths
from reportlab.pdfgen.canvas import Canvas
from test_jobs import work

from paperkit import tools
from paperkit.checks import pdfa

pytestmark = pytest.mark.skipif(not shutil.which('gs'), reason='ghostscript is not installed')
needs_vera = pytest.mark.skipif(not shutil.which('verapdf'), reason='verapdf is not installed')


def test_fonts_colors_and_label_are_inside(tmpdir):
    out, seen = str(tmpdir.join('out.pdf')), []
    path = make_pdf(tmpdir.join('a.pdf'), [201, 202])
    tools.convert_to_pdfa(path, out, lambda *done: seen.append(done))
    assert widths(out) == [201, 202]
    assert seen[-1] == (2, 2)
    with pikepdf.open(out) as pdf:
        assert pdf.open_metadata().pdfa_status == '2B'
        assert pdf.Root.OutputIntents[0].DestOutputProfile.read_bytes()
        for _, font in pdf.pages[0].Resources.Font.items():
            assert '/FontFile3' in font.FontDescriptor or '/FontFile2' in font.FontDescriptor
    with fitz.open(out) as doc:
        assert doc[1].get_text().strip() == 'width 202'


def test_nothing_else_is_left_in_the_folder(tmpdir):
    path = make_pdf(tmpdir.join('a.pdf'), [201])
    tools.convert_to_pdfa(path, str(tmpdir.join('out.pdf')))
    assert sorted(os.listdir(str(tmpdir))) == ['a.pdf', 'out.pdf']


def test_scripts_and_attached_files_are_left_out(tmpdir):
    path, out = str(tmpdir.join('a.pdf')), str(tmpdir.join('out.pdf'))
    with pikepdf.open(make_pdf(tmpdir.join('plain.pdf'), [201])) as pdf:
        pdf.attachments['prices.txt'] = b'secret price'
        pdf.Root.OpenAction = pikepdf.Dictionary(
            S=pikepdf.Name.JavaScript, JS=pikepdf.String('app.alert(1)')
        )
        pdf.save(path)
    tools.convert_to_pdfa(path, out)
    with pikepdf.open(out) as pdf:
        assert len(pdf.attachments) == 0
        assert '/OpenAction' not in pdf.Root
        streams = [thing for thing in pdf.objects if isinstance(thing, pikepdf.Stream)]
        assert not any(b'secret price' in stream.read_bytes() for stream in streams[:50])


def test_layers(tmpdir):
    path, out = str(tmpdir.join('a.pdf')), str(tmpdir.join('out.pdf'))
    with fitz.open(make_pdf(tmpdir.join('plain.pdf'), [201])) as doc:
        layer = doc.add_ocg('Notes')
        doc[0].insert_text((20, 40), 'on a layer', oc=layer)
        doc.save(path)
    tools.convert_to_pdfa(path, out)
    with fitz.open(out) as doc:
        assert 'on a layer' in doc[0].get_text()
    with pikepdf.open(out) as pdf:
        # older ghostscript keeps the text but not the layer
        if '/OCProperties' in pdf.Root:
            layers = pdf.Root.OCProperties
            assert str(layers.D.Name) == 'Layers' and '/AS' not in layers.D
            assert len(layers.D.Order) == len(layers.OCGs) == 1


def test_postscript_program(tmpdir):
    path = tmpdir.join('a.pdf')
    path.write('%!PS\n(x) print')
    with pytest.raises(ValueError):
        tools.convert_to_pdfa(str(path), str(tmpdir.join('out.pdf')))


def convert(client, tmpdir):
    c = Canvas(str(tmpdir.join('a.pdf')))
    c.drawString(60, 700, 'Minutes 2025')
    c.save()
    with open(str(tmpdir.join('a.pdf')), 'rb') as f:
        r = client.post('/pdfa', files={'files': ('a.pdf', f)})
    work()
    assert b'OutputIntents' in client.get(f'{r.url}/file').content
    return client.get(r.url).text


@needs_vera
def test_result_is_checked(client, queue, tmpdir):
    page = convert(client, tmpdir)
    assert 'veraPDF' in page and 'found no problem' in page


def test_without_verapdf(client, queue, tmpdir, monkeypatch):
    monkeypatch.setattr('paperkit.slow.check_pdfa', lambda name: None)
    assert 'nobody checked it' in convert(client, tmpdir)


@needs_vera
def test_problems(tmpdir):
    report = pdfa.check_pdfa(make_pdf(tmpdir.join('a.pdf'), [201, 202]))
    assert not report.passed
    assert any(problem.page == 1 and 'embedded' in problem.text for problem in report.problems)


@needs_vera
@pytest.mark.parametrize('data', [b'', b'%PDF-1.4\nnothing'])
def test_check_of_a_broken_file(tmpdir, data):
    path = tmpdir.join('a.pdf')
    path.write_binary(data)
    assert pdfa.check_pdfa(str(path)) is None


def test_problems_on_the_page(client, queue, tmpdir, monkeypatch):
    problem = pdfa.Problem('The font <b> is missing', '6.2', 3, 2)
    report = pdfa.Report('veraPDF 1', False, 144, [problem], 1)
    monkeypatch.setattr('paperkit.slow.check_pdfa', lambda name: report)
    page = convert(client, tmpdir)
    assert 'This file is not a correct pdf/a' in page and 'found 1 problem.' in page
    assert 'The font &lt;b&gt; is missing <small>page 2, rule 6.2, 3 times</small>' in page


def test_links_and_notes_stay(tmpdir):
    path, out = str(tmpdir.join('a.pdf')), str(tmpdir.join('out.pdf'))
    with fitz.open(make_pdf(tmpdir.join('plain.pdf'), [201, 202])) as doc:
        box = fitz.Rect(10, 10, 60, 30)
        doc[0].insert_link({'kind': fitz.LINK_URI, 'from': box, 'uri': 'https://example.org/'})
        doc[0].insert_link({'kind': fitz.LINK_GOTO, 'from': box + (0, 30, 0, 30), 'page': 1})
        doc[0].add_rect_annot(box + (0, 60, 0, 60))
        doc.save(path)
    tools.convert_to_pdfa(path, out)
    with fitz.open(out) as doc:
        links = doc[0].get_links()
        assert links[0]['uri'] == 'https://example.org/' and links[1]['page'] == 1
        assert [note.type[1] for note in doc[0].annots()] == ['Square']
