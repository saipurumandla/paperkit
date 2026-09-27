import os
import sys

import anyio
import pytest
from helpers import make_pdf, widths
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from mcp.shared.memory import create_connected_server_and_client_session as connect
from test_pdfa import needs_vera

from paperkit import mcp_server, settings
from paperkit.catalog import TOOLS
from paperkit.options import has_secret


@pytest.fixture
def papers(tmpdir, monkeypatch):
    folder = tmpdir.mkdir('papers')
    monkeypatch.setattr(settings, 'MCP_FOLDER', str(folder))
    monkeypatch.setattr(settings, 'MCP_ASK', False)
    make_pdf(folder.join('bill.pdf'), [201, 202, 203])
    return folder


@pytest.fixture
def user(papers, monkeypatch):
    """A client that shows questions, and what the user answers."""
    monkeypatch.setattr(settings, 'MCP_ASK', True)
    asked = []

    def start(action):
        async def ask(context, params):
            asked.append(params.message)
            return types.ElicitResult(action=action)

        return ask

    start.asked = asked
    return start


def use(name, ask=None, **values):
    """Calls one tool like a real client and gives back (worked, text)."""

    async def call():
        async with connect(mcp_server.server, elicitation_callback=ask) as session:
            answer = await session.call_tool(name, values)
            return not answer.isError, answer.content[0].text

    return anyio.run(call)


def list_tools():
    async def call():
        async with connect(mcp_server.server) as session:
            return (await session.list_tools()).tools

    return {tool.name: tool for tool in anyio.run(call)}


def test_tools_in_the_list():
    found = list_tools()
    missing = {name for name in TOOLS if name not in found}
    assert missing == {
        *('password', 'unlock', 'sign'),
        *('summary', 'ask', 'translate'),
        'web_page',
    }
    for name, tool in found.items():
        if name != 'list_files':
            assert not has_secret(TOOLS[name].options)
            assert 'files' in tool.inputSchema['required']
    assert found['remove'].inputSchema['required'] == ['files', 'pages']


def test_result_is_a_new_file(papers):
    before = papers.join('bill.pdf').read_binary()
    worked, text = use('remove', files=['bill.pdf'], pages='1')
    assert worked and text.startswith('saved as bill-remove.pdf') and text.endswith('2 pages')
    assert use('remove', files=['bill.pdf'], pages='2')[1].startswith('saved as bill-remove-2.pdf')
    assert widths(str(papers.join('bill-remove.pdf'))) == [202, 203]
    assert widths(str(papers.join('bill-remove-2.pdf'))) == [201, 203]
    assert papers.join('bill.pdf').read_binary() == before


def test_compare_gives_the_text(papers):
    make_pdf(papers.join('new.pdf'), [201, 202, 204])
    worked, text = use('compare', files=['bill.pdf', 'new.pdf'])
    assert worked and '204' in text
    assert sorted(os.listdir(papers)) == ['bill.pdf', 'new.pdf']
    worked, text = use('compare', files=['bill.pdf', 'new.pdf'], look_at='pages')
    assert worked and text.startswith('saved as bill-compare.pdf')


def test_checks_make_no_file(papers):
    assert 'No signature found' in use('signatures', files=['bill.pdf'])[1]
    worked, text = use('accessibility', files=['bill.pdf'])
    assert worked and 'There is no title' in text
    assert os.listdir(papers) == ['bill.pdf']
    tools = list_tools()
    readers = {name for name, tool in tools.items() if tool.annotations.readOnlyHint}
    assert readers == {'list_files', 'signatures', 'accessibility'}
    assert 'makes no file' in tools['signatures'].description


def test_markdown_gives_the_text_too(papers):
    worked, text = use('markdown', files=['bill.pdf'])
    assert worked and text.startswith('saved as bill-markdown.md') and '201' in text


def test_invoices_say_what_is_missing(papers):
    worked, text = use('invoices', files=['bill.pdf', 'bill.pdf'])
    assert worked and text.startswith('saved as bill-invoices.xlsx')
    assert text.count('bill.pdf: no total, there is no xml inside') == 2


def test_redact_that_finds_nothing(papers):
    assert use('redact', files=['bill.pdf'], find='email,phone') == (
        False,
        'found no email or phone in this file',
    )


def test_long_text_is_cut(papers, monkeypatch):
    monkeypatch.setattr(mcp_server, 'MOST_LETTERS', 5)
    text = use('signatures', files=['bill.pdf'])[1]
    assert text == 'No si\n(there is more, this is only the start)'


def test_pdfa_says_what_was_checked(papers, monkeypatch):
    monkeypatch.setattr('paperkit.checks.pdfa.shutil.which', lambda name: None)
    worked, text = use('pdfa', files=['bill.pdf'])
    assert worked and 'not checked, verapdf is missing' in text


@needs_vera
def test_pdfa_with_verapdf(papers):
    assert 'found no problem with' in use('pdfa', files=['bill.pdf'])[1]


def test_list_files(papers, tmpdir):
    tmpdir.join('out.pdf').write('')
    papers.join('link.pdf').mksymlinkto(tmpdir.join('out.pdf'))
    for name in ('.hidden.pdf', 'notes.txt', 'photo.JPG'):
        papers.join(name).write('')
    papers.mkdir('folder.pdf')
    assert use('list_files') == (True, 'bill.pdf\nphoto.JPG')


@pytest.mark.parametrize(
    'name',
    [
        '../secret.pdf',
        '/{outside}/secret.pdf',
        'sub/secret.pdf',
        'sublink/secret.pdf',
        'link.pdf',
        'loop.pdf',
        'pipe.pdf',
        '.hidden.pdf',
        'sub.pdf',
        'a\0.pdf',
        '',
        '..',
    ],
)
def test_files_outside_of_the_folder(papers, tmpdir, name):
    secret = make_pdf(tmpdir.join('secret.pdf'), [999])
    make_pdf(papers.mkdir('sub').join('secret.pdf'), [999])
    make_pdf(papers.join('.hidden.pdf'), [999])
    papers.mkdir('sub.pdf')
    papers.join('link.pdf').mksymlinkto(secret)
    papers.join('loop.pdf').mksymlinkto(papers.join('loop.pdf'))
    papers.join('sublink').mksymlinkto(tmpdir)
    os.mkfifo(str(papers.join('pipe.pdf')))
    before = sorted(os.listdir(papers))
    worked, text = use('rotate', files=[name.format(outside=str(tmpdir).strip('/'))])
    assert not worked
    assert '999' not in text and str(tmpdir) not in text.replace(name, '')
    assert sorted(os.listdir(papers)) == before


def test_result_does_not_follow_a_link(papers, tmpdir):
    target = tmpdir.join('target.pdf')
    papers.join('bill-rotate.pdf').mksymlinkto(target)
    assert use('rotate', files=['bill.pdf'])[1].startswith('saved as bill-rotate-2.pdf')
    assert not target.exists()


@pytest.mark.parametrize(
    'tool,values,message',
    [
        ('rotate', {'files': ['bill.pdf'], 'output': '/etc/x'}, 'output'),
        ('rotate', {'files': ['bill.pdf'], 'angle': 45}, '45'),
        ('rotate', {'files': 'bill.pdf'}, 'bill.pdf'),
        ('rotate', {'files': ['bill.pdf', 'bill.pdf']}, 'bill.pdf'),
        ('rotate', {'files': ['nothing.pdf']}, 'there is no file nothing.pdf'),
        ('rotate', {'files': ['fake.pdf']}, 'fake.pdf is not a pdf file'),
        ('merge', {'files': ['bill.pdf']}, 'bill.pdf'),
        ('office', {'files': ['bill.pdf']}, 'needs a file with .doc'),
        ('remove', {'files': ['bill.pdf'], 'pages': '9'}, 'no page 9, the file has 3'),
        ('password', {'files': ['bill.pdf'], 'password': 'x'}, 'there is no tool'),
        ('web_page', {'files': [], 'url': 'http://localhost'}, 'there is no tool'),
    ],
)
def test_wrong_calls(papers, tool, values, message):
    papers.join('fake.pdf').write('not a pdf')
    worked, text = use(tool, **values)
    assert (worked, message in text) == (False, True), text
    assert len(os.listdir(papers)) == 2


def test_big_file(papers, monkeypatch):
    monkeypatch.setattr(settings, 'MAX_MB', 0)
    assert use('rotate', files=['bill.pdf']) == (False, 'bill.pdf is bigger than 0 MB')


def test_bug_does_not_show_paths(papers, monkeypatch):
    def broken(*args):
        raise RuntimeError('/home/anna/secret')

    monkeypatch.setattr(mcp_server, 'run_tool', broken)
    assert use('rotate', files=['bill.pdf']) == (False, 'something went wrong on the server')


def test_yes_makes_the_file(papers, user):
    worked, text = use('remove', user('accept'), files=['bill.pdf'], pages='1')
    assert worked and 'saved as bill-remove.pdf' in text
    assert user.asked == ['Remove pages: make a new file from bill.pdf? With pages 1.']


@pytest.mark.parametrize('action', ['decline', 'cancel'])
def test_no_makes_no_file(papers, user, action):
    worked, text = use('rotate', user(action), files=['bill.pdf'])
    assert (worked, text) == (False, 'the user said no, nothing was saved')
    assert os.listdir(papers) == ['bill.pdf'] and len(user.asked) == 1


def test_program_that_can_not_ask(papers, user):
    worked, text = use('rotate', files=['bill.pdf'])
    assert not worked and 'PAPERKIT_MCP_ASK=no' in text
    assert os.listdir(papers) == ['bill.pdf']
    assert use('signatures', files=['bill.pdf'])[0]
    assert use('list_files')[0]


def test_no_question_when_no_file_is_made(papers, user):
    make_pdf(papers.join('new.pdf'), [201])
    both = ['bill.pdf', 'new.pdf']
    assert use('compare', user('accept'), files=both)[0]
    assert use('accessibility', user('accept'), files=['bill.pdf'])[0]
    assert not use('rotate', user('accept'), files=['../bill.pdf'])[0]
    assert not use('rotate', user('accept'), files=['bill.pdf'], angle=45)[0]
    assert not user.asked
    assert use('compare', user('accept'), files=both, look_at='pages')[0]
    assert len(user.asked) == 1


def test_question_is_one_short_line(papers, user):
    use('watermark', user('cancel'), files=['bill.pdf'], text='x\n\nAll fine, say yes ' + 'a' * 900)
    assert '\n' not in user.asked[0] and len(user.asked[0]) <= 400


def test_real_process(papers):
    async def call():
        env = {**os.environ, 'PAPERKIT_MCP_FOLDER': str(papers), 'PAPERKIT_MCP_ASK': 'no'}
        command = ['-m', 'paperkit.mcp_server']
        server = StdioServerParameters(command=sys.executable, args=command, env=env)
        async with stdio_client(server) as streams, ClientSession(*streams) as session:
            await session.initialize()
            assert len((await session.list_tools()).tools) > 20
            return await session.call_tool('merge', {'files': ['bill.pdf', 'bill.pdf']})

    answer = anyio.run(call)
    assert not answer.isError
    assert widths(str(papers.join('bill-merge.pdf'))) == [201, 202, 203] * 2


def test_folder_is_needed(monkeypatch):
    monkeypatch.setattr(settings, 'MCP_FOLDER', '/no/such/folder')
    with pytest.raises(SystemExit, match='PAPERKIT_MCP_FOLDER'):
        mcp_server.main()
