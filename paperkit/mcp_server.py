"""The pdf tools for programs that speak mcp, over stdin and stdout.

Start it with: PAPERKIT_MCP_FOLDER=~/papers paperkit-mcp
"""

import os
import shutil
import tempfile
from typing import Any

import anyio
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from paperkit import options, settings
from paperkit.catalog import TOOLS, Tool
from paperkit.work import PREFIX
from paperkit.workflows.run import describe, run_tool

ENDINGS = {
    'pdf': ('.pdf',),
    'image': ('.jpg', '.jpeg', '.png'),
    'office': ('.doc', '.docx', '.odt', '.xls', '.xlsx', '.ods', '.ppt', '.pptx', '.odp'),
}
# longer results are only in the file
MOST_LETTERS = 20000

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
    text = f'{tool.title}, {tool.text}. Makes a new file ({tool.gives}).'
    return types.Tool(name=tool.name, description=text, inputSchema=schema)


def list_files() -> str:
    endings = tuple(ending for group in ENDINGS.values() for ending in group)
    names = sorted(
        name for name in os.listdir(settings.MCP_FOLDER) if name.lower().endswith(endings)
    )
    return '\n'.join(names) or 'there are no files'


def find_file(name: str, tool: Tool) -> str:
    if not name.lower().endswith(ENDINGS[tool.kind]):
        raise ValueError(f'{tool.title} needs a file with {" ".join(ENDINGS[tool.kind])}')
    path = os.path.join(settings.MCP_FOLDER, name)
    if not os.path.isfile(path):
        raise ValueError(f'there is no file {name}')
    return path


def save_result(result: str, first: str, tool: Tool) -> str:
    """Puts the result beside the files under a name that is free."""
    base = f'{os.path.splitext(os.path.basename(first))[0]}-{tool.name.replace("_", "-")}'
    ending = os.path.splitext(result)[1]
    name, number = base + ending, 2
    while os.path.exists(os.path.join(settings.MCP_FOLDER, name)):
        name, number = f'{base}-{number}{ending}', number + 1
    shutil.copyfile(result, os.path.join(settings.MCP_FOLDER, name))
    return name


def use_tool(name: str, values: dict[str, Any]) -> str:
    tool = TOOLS.get(name)
    if tool is None or not is_here(tool):
        raise ValueError(f'there is no tool with the name "{name[:40]}"')
    names = values.pop('files', None) or []
    most = len(names) if tool.many and not tool.ordered else tool.least
    if not tool.least <= len(names) <= most:
        raise ValueError(f'{tool.title} needs {tool.least} file{"s" if tool.least > 1 else ""}')
    files = {find_file(file, tool): os.path.basename(file) for file in names}
    chosen = options.read_options(tool.options, values)
    with tempfile.TemporaryDirectory(prefix=PREFIX) as folder:
        result = run_tool(name, chosen, files, folder)
        report = describe(result)
        saved = save_result(result, names[0], tool)
        answer = f'saved as {saved}, {report["size"]} bytes'
        if report['pages']:
            answer += f', {report["pages"]} pages'
        if result.endswith('.txt'):
            with open(result, encoding='utf-8') as f:
                answer += '\n\n' + f.read(MOST_LETTERS)
    return answer


@server.list_tools()
async def show_tools() -> list[types.Tool]:
    files = types.Tool(
        name='list_files',
        description='Names of the pdf files, images and documents that can be used.',
        inputSchema={'type': 'object', 'properties': {}},
    )
    return [files, *(describe_tool(tool) for tool in TOOLS.values() if is_here(tool))]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[types.TextContent]:
    if name == 'list_files':
        text = list_files()
    else:
        text = await anyio.to_thread.run_sync(use_tool, name, dict(arguments))
    return [types.TextContent(type='text', text=text)]


async def serve() -> None:
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


def main() -> None:
    if not settings.MCP_FOLDER:
        raise SystemExit('PAPERKIT_MCP_FOLDER must be the folder with your files')
    anyio.run(serve)


if __name__ == '__main__':
    main()
