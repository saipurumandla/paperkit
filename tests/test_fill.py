import json

import pikepdf
import pytest
from reportlab.pdfgen import canvas
from test_redact import read

from paperkit import tools


@pytest.fixture
def form(tmpdir):
    path = str(tmpdir.join('form.pdf'))
    c = canvas.Canvas(path)
    c.acroForm.textfield(name='person', x=50, y=700, width=250, height=22, maxlen=20)
    c.acroForm.textfield(
        name='number', x=50, y=650, width=250, height=22, value='12', fieldFlags='readOnly'
    )
    c.acroForm.choice(name='land', value='Peru', options=['Peru', 'Chile'], x=50, y=600)
    for i, value in enumerate(['cat', 'dog']):
        c.acroForm.radio(name='pet', value=value, selected=not i, x=50 + i * 40, y=550)
    c.acroForm.checkbox(name='agree', x=50, y=500)
    c.showPage()
    c.save()
    return path


def fill(source, **values):
    tools.fill_form(source, source + '-out', json.dumps(values))
    return source + '-out'


def states(path):
    with pikepdf.open(path) as pdf:
        return {
            str(note.T) if '/T' in note else f'{note.Parent.T} {i}': str(note.AS)
            for i, note in enumerate(pdf.pages[0].Annots)
            if '/AS' in note
        }


def test_fill(form):
    out = fill(form, person='Zoë Müller', land='Chile', pet='dog', agree=True)
    text = read(out)
    assert 'Zoë Müller' in text and 'Chile' in text and 'Peru' not in text and '12' in text
    assert list(states(out).values()) == ['/Off', '/dog', '/Yes']
    with pikepdf.open(out) as pdf:
        fields = {str(field.T): field for field in pdf.Root.AcroForm.Fields}
        assert (str(fields['person'].V), str(fields['pet'].V)) == ('Zoë Müller', '/dog')


def test_fill_again(form):
    out = fill(fill(form, person='Anna', agree=True, pet='dog'), person='Ben', agree=False)
    assert 'Ben' in read(out) and 'Anna' not in read(out)
    assert list(states(out).values()) == ['/Off', '/dog', '/Off']


@pytest.mark.parametrize(
    'values,error',
    [
        ({}, 'at least one'),
        ({'other': 'x'}, 'no field'),
        ({'number': '13'}, 'can not be changed'),
        ({'person': 'x' * 21}, '20 letters'),
        ({'person': 'Zażółć'}, 'latin'),
        ({'person': True}, 'text'),
        ({'person': 5}, 'text'),
        (['person'], 'at least one'),
    ],
)
def test_bad_values(form, values, error):
    with pytest.raises(ValueError, match=error):
        tools.fill_form(form, form + '-out', json.dumps(values))


def test_no_json(form):
    with pytest.raises(ValueError, match='json'):
        tools.fill_form(form, form + '-out', '{person')


def change_root(path, change):
    with pikepdf.open(path, allow_overwriting_input=True) as pdf:
        change(pdf)
        pdf.save(path)
    return path


def test_other_kinds_of_files(tmpdir, form):
    c = canvas.Canvas(str(tmpdir.join('a.pdf')))
    c.drawString(50, 50, 'no form')
    c.showPage()
    c.save()
    path = str(tmpdir.join('a.pdf'))
    with pytest.raises(ValueError, match='no form'):
        fill(path, person='x')

    def add_xfa(pdf):
        pdf.Root.AcroForm = pikepdf.Dictionary(XFA='x', Fields=[])

    with pytest.raises(ValueError, match='adobe'):
        fill(change_root(path, add_xfa), person='x')

    def sign(pdf):
        pdf.pages[0].Annots.append(
            pdf.make_indirect(
                pikepdf.Dictionary(
                    Subtype=pikepdf.Name.Widget,
                    FT=pikepdf.Name.Sig,
                    T='sign',
                    V=pikepdf.Dictionary(),
                    Rect=[0, 0, 0, 0],
                )
            )
        )

    with pytest.raises(ValueError, match='signed'):
        fill(change_root(form, sign), person='x')


def test_fill_in_api(client, form):
    with open(form, 'rb') as f:
        r = client.post(
            '/api/tools/fill', data={'values': '{"person": "Anna"}'}, files={'files': ('a.pdf', f)}
        )
    assert r.status_code == 200
    assert 'filled.pdf' in r.headers['content-disposition']
