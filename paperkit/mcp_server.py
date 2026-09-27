"""The pdf tools for programs that speak mcp, over stdin and stdout.

Start it with: PAPERKIT_MCP_FOLDER=~/papers paperkit-mcp
"""

import logging
import os
import shutil
import stat
import tempfile
import uuid
from typing import Any, NamedTuple

import anyio
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from paperkit import jobs, options, settings
from paperkit.catalog import TOOLS, Tool
from paperkit.files import user_message
from paperkit.views import load_view
from paperkit.work import KINDS, PREFIX
from paperkit.workflows.run import describe, run_tool

ENDINGS = {
    'pdf': ('.pdf',),
    'image': ('.jpg', '.jpeg', '.png'),
    'office': ('.doc', '.docx', '.odt', '.xls', '.xlsx', '.ods', '.ppt', '.pptx', '.odp'),
}
# longer results are only in the file
MOST_LETTERS = 20000
MOST_RESULTS = 100
LONGEST_QUESTION = 400

log = logging.getLogger('paperkit')
server: Server = Server('paperkit', instructions='Results are new files, the old ones stay.')


def is_here(tool: Tool) -> bool:
    # no passwords and keys in a chat, no web, and who asks has a model already
    secret = tool.extra or options.has_secret(tool.options)
    return not secret and tool.kind is not None and not tool.model


def describe_tool(tool: Tool) -> types.Tool:
    schema = tool.options.model_json_schema()
    files = {
        'type': 'array',
        'items': {'type': 'string'},
        'minItems': tool.least,
        'description': f'names of files, {" ".join(ENDINGS[tool.kind])}',
    }
    if not tool.many or tool.ordered:
        files['maxItems'] = tool.least
    schema['properties'] = {'files': files, **schema['properties']}
    schema['required'] = ['files', *tool.required]
    text = f'{tool.title}, {tool.text}.'
    if tool.only_looks:
        text += ' Gives back a text and makes no file.'
    elif tool.name == 'compare':
        text += ' Gives back a text, or makes a new file when it looks at the pages.'
    else:
        text += f' Makes a new file ({tool.gives}).'
    hints = types.ToolAnnotations(
        readOnlyHint=tool.only_looks, destructiveHint=False, openWorldHint=False
    )
    return types.Tool(
        name=tool.name, title=tool.title, description=text, inputSchema=schema, annotations=hints
    )


def list_files() -> str:
    endings = tuple(ending for group in ENDINGS.values() for ending in group)
    with os.scandir(settings.MCP_FOLDER) as entries:
        names = sorted(
            entry.name
            for entry in entries
            if entry.is_file(follow_symlinks=False)
            and entry.name.lower().endswith(endings)
            and not entry.name.startswith('.')
        )
    return '\n'.join(names) or 'there are no files'


def take_file(name: str, tool: Tool, folder: str) -> str:
    """Copies a file out of the one folder, so no tool ever gets a path from outside."""
    path = os.path.join(settings.MCP_FOLDER, name)
    try:
        # a link could go to any file of this computer, and opening a pipe would wait forever
        source = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        raise ValueError(f'there is no file {name}')
    copy = os.path.join(folder, uuid.uuid4().hex)
    with open(source, 'rb') as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f'there is no file {name}')
        if info.st_size > settings.MAX_MB * 1024 * 1024:
            raise ValueError(f'{name} is bigger than {settings.MAX_MB} MB')
        check, kind = KINDS[tool.kind]
        if not check(f.read(1024)):
            raise ValueError(f'{name} is not a {kind}')
        f.seek(0)
        with open(copy, 'wb') as out:
            shutil.copyfileobj(f, out)
    return copy


def save_result(result: str, first: str, tool: Tool) -> str:
    """Puts the result beside the files under a name that is free."""
    base = f'{os.path.splitext(first)[0]}-{tool.name.replace("_", "-")}'
    ending = os.path.splitext(result)[1]
    for number in range(1, MOST_RESULTS + 1):
        name = f'{base}{f"-{number}" if number > 1 else ""}{ending}'
        try:
            # x never opens a file or link that is there already
            out = open(os.path.join(settings.MCP_FOLDER, name), 'xb')
        except FileExistsError:
            continue
        with out, open(result, 'rb') as f:
            shutil.copyfileobj(f, out)
        return name
    raise ValueError(f'there are too many results of {first}, move some away')


def read_text(path: str) -> str:
    with open(path, encoding='utf-8') as f:
        text = f.read(MOST_LETTERS + 1)
    if len(text) > MOST_LETTERS:
        return text[:MOST_LETTERS] + '\n(there is more, this is only the start)'
    return text


def describe_pdfa(folder: str) -> str:
    report = load_view(folder)['report']
    if not report:
        return 'not checked, verapdf is missing or could not read it'
    if report['passed']:
        return f'{report["program"]} found no problem with {report["rules"]} rules of PDF/A-2b'
    problems = '\n'.join(problem['text'] for problem in report['problems'])
    return f'{report["program"]} found problems, this is not a correct PDF/A-2b:\n{problems}'


def describe_invoices(folder: str) -> str:
    return '\n'.join(
        f'{one["file"]}: {one["total"] or "no total"} {one["currency"]}'.strip() + ', '
        f'{", ".join(one["problems"]) or "no problem found"}'
        for one in load_view(folder)['invoices']
    )


class Call(NamedTuple):
    tool: Tool
    names: list[str]
    options: options.Options

    @property
    def writes(self) -> bool:
        if self.tool.name == 'compare':
            return self.options.look_at == 'pages'
        return not self.tool.only_looks


def check_name(name: str, tool: Tool) -> None:
    if not name.lower().endswith(ENDINGS[tool.kind]):
        raise ValueError(f'{tool.title} needs a file with {" ".join(ENDINGS[tool.kind])}')
    if os.path.basename(name) != name or name.startswith('.') or not name.isprintable():
        raise ValueError('only names of files in the folder work here, no paths')


def read_call(name: str, values: dict[str, Any]) -> Call:
    tool = TOOLS.get(name)
    if tool is None or not is_here(tool):
        raise ValueError(f'there is no tool with the name "{name[:40]}"')
    names = values.pop('files', None)
    if not isinstance(names, list) or not all(isinstance(file, str) for file in names):
        raise ValueError('files must be a list of names')
    most = len(names) if tool.many and not tool.ordered else tool.least
    if not tool.least <= len(names) <= most:
        raise ValueError(f'{tool.title} needs {tool.least} file{"s" if tool.least > 1 else ""}')
    for file in names:
        check_name(file, tool)
    return Call(tool, names, options.read_options(tool.options, values))


def describe_call(call: Call) -> str:
    chosen = call.options.model_dump(exclude_defaults=True)
    text = f'{call.tool.title}: make a new file from {", ".join(call.names)}?'
    if chosen:
        text += ' With ' + ', '.join(f'{name} {value}' for name, value in chosen.items()) + '.'
    # one line, a value must not look like a second question
    return ' '.join(text.split())[:LONGEST_QUESTION]


async def ask_user(call: Call) -> None:
    """The program shows the question, and only a yes of the user makes a file."""
    context = server.request_context
    wanted = types.ClientCapabilities(elicitation=types.ElicitationCapability())
    if not context.session.check_client_capability(wanted):
        raise ValueError(
            'this program can not ask you before a file is made. '
            'Start paperkit with PAPERKIT_MCP_ASK=no when it should work without a question'
        )
    answer = await context.session.elicit(
        describe_call(call), {'type': 'object', 'properties': {}}, context.request_id
    )
    if answer.action != 'accept':
        raise ValueError('the user said no, nothing was saved')


def use_tool(call: Call) -> str:
    tool = call.tool
    with tempfile.TemporaryDirectory(prefix=PREFIX) as folder:
        files = {take_file(file, tool, folder): file for file in call.names}
        try:
            result = run_tool(tool.name, call.options, files, folder)
        except ValueError as e:
            raise ValueError(user_message(e, files))
        except Exception as e:
            log.error('%s broke, %s', tool.name, type(e).__name__)
            raise ValueError(jobs.BROKEN)
        if result.endswith('.txt'):
            return read_text(result)
        report = describe(result)
        saved = save_result(result, call.names[0], tool)
        answer = f'saved as {saved}, {report["size"]} bytes'
        if report['pages']:
            answer += f', {report["pages"]} pages'
        if tool.name == 'pdfa':
            answer += f', {describe_pdfa(folder)}'
        if tool.name == 'invoices':
            answer += f'\n\n{describe_invoices(folder)}'
        if tool.name == 'markdown':
            answer += f'\n\n{read_text(result)}'
    return answer


@server.list_tools()
async def show_tools() -> list[types.Tool]:
    files = types.Tool(
        name='list_files',
        description='Names of the pdf files, images and documents that can be used.',
        inputSchema={'type': 'object', 'properties': {}},
        annotations=types.ToolAnnotations(readOnlyHint=True, openWorldHint=False),
    )
    return [files, *(describe_tool(tool) for tool in TOOLS.values() if is_here(tool))]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[types.TextContent]:
    if name == 'list_files':
        text = list_files()
    else:
        call = read_call(name, dict(arguments))
        if settings.MCP_ASK and call.writes:
            await ask_user(call)
        text = await anyio.to_thread.run_sync(use_tool, call)
    return [types.TextContent(type='text', text=text)]


async def serve() -> None:
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def main() -> None:
    if not os.path.isdir(settings.MCP_FOLDER):
        raise SystemExit('PAPERKIT_MCP_FOLDER must be the folder with your files')
    anyio.run(serve)


if __name__ == '__main__':
    main()
