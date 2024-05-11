import pytest
from reportlab.pdfgen import canvas

from paperkit import tools
from paperkit.tools.find import find_in


def found(text, kind, words=''):
    return [text[start:end] for start, end in find_in(text, kind, words)]


@pytest.mark.parametrize(
    'kind,text,expected',
    [
        (
            'email',
            'write to anna.b+x@mail.example.org, or <j@x.de>.',
            ['anna.b+x@mail.example.org', 'j@x.de'],
        ),
        ('email', 'a @ b, me@home, @name', []),
        (
            'phone',
            'call +49 30 1234567 or (030) 123-4567 or 0171/1234567.',
            ['+49 30 1234567', '(030) 123-4567', '0171/1234567'],
        ),
        ('phone', 'on 03.04.2022 we paid 0.50 for 1234567 items', []),
        ('iban', 'IBAN: DE89 3704 0044 0532 0130 00 BIC COBADEFF', ['DE89 3704 0044 0532 0130 00']),
        (
            'iban',
            'gb29nwbk60161331926819 and DE89 3704 0044 0532 0130 01',
            ['gb29nwbk60161331926819'],
        ),
        (
            'card',
            'card 4111 1111 1111 1111, 4111-1111-1111-1112 and 0000000000000000',
            ['4111 1111 1111 1111'],
        ),
    ],
)
def test_patterns(kind, text, expected):
    assert found(text, kind) == expected


def test_words_over_two_lines():
    assert found('Dear Anna\nSmith, ANNA  SMITH', 'text', 'anna smith') == [
        'Anna\nSmith',
        'ANNA  SMITH',
    ]
    assert found('1.50 and 1x50', 'text', '1.50') == ['1.50']


@pytest.fixture
def letter(tmpdir):
    c = canvas.Canvas(str(tmpdir.join('a.pdf')), pagesize=(400, 400))
    c.drawString(50, 300, 'Please ask Anna')
    c.drawString(50, 280, 'Smith, anna@example.org')
    c.showPage()
    c.setPageRotation(90)
    c.drawString(50, 300, 'Anna Smith is here')
    c.save()
    return str(tmpdir.join('a.pdf'))


def test_places(letter):
    places = tools.find_text(letter, 'text', 'anna smith')
    assert [place[0] for place in places] == [1, 1, 2]
    page, x, y, width, height = places[0]
    assert (x, y) == (pytest.approx(40, abs=1.5), pytest.approx(32, abs=2))
    # a turned page, so the box stands
    assert places[2][3] < places[2][4]


def test_found_places_can_be_redacted(tmpdir, letter):
    out = str(tmpdir.join('out.pdf'))
    places = tools.find_text(letter, 'text', 'anna smith') + tools.find_text(letter, 'email')
    tools.redact(letter, out, ';'.join(','.join(map(str, place)) for place in places))
    for words in ('anna', 'smith', 'example'):
        assert tools.find_text(out, 'text', words) == []
    assert len(tools.find_text(out, 'text', 'please ask')) == 1
    assert len(tools.find_text(out, 'text', 'is here')) == 1


@pytest.mark.parametrize('kind,words', [('', ''), ('name', ''), ('text', ''), ('text', ' a ')])
def test_bad_search(letter, kind, words):
    with pytest.raises(ValueError):
        tools.find_text(letter, kind, words)


def test_scan_without_text(tmpdir):
    c = canvas.Canvas(str(tmpdir.join('a.pdf')))
    c.rect(10, 10, 50, 50)
    c.save()
    with pytest.raises(ValueError, match='ocr'):
        tools.find_text(str(tmpdir.join('a.pdf')), 'email')


def test_find_page(client, letter):
    def ask(**fields):
        with open(letter, 'rb') as f:
            return client.post('/redact/find', data=fields, files={'files': ('a.pdf', f)})

    assert len(ask(kind='email').json()['found']) == 1
    assert ask(kind='iban').json() == {'found': []}
    r = ask(kind='text', text='x')
    assert (r.status_code, 'at least 2' in r.json()['error']) == (400, True)


def test_find_and_redact_in_api(client, letter, tmpdir):
    with open(letter, 'rb') as f:
        r = client.post(
            '/api/tools/redact',
            data={'find': 'email,text', 'text': 'smith'},
            files={'files': ('a.pdf', f)},
        )
    assert r.status_code == 200
    tmpdir.join('out.pdf').write_binary(r.content)
    assert tools.find_text(str(tmpdir.join('out.pdf')), 'email') == []
    assert len(tools.find_text(str(tmpdir.join('out.pdf')), 'text', 'anna')) == 2
