from pydantic import BaseModel

from paperkit.ask.client import ask_model
from paperkit.catalog import TOOLS, Tool

LONGEST = 500
RULES = """You put pdf tools in an order for a person who says what should happen with a file.
These are all the tools, every one with its options:

{tools}

Send the steps in the order they have to run. Use only these tools and only as many as the
person asked for. Take an option only when the person said something about it, and never invent
page numbers, names or other values. When something can not be done with these tools, write it
in not_possible, in a few words and in the language of the person. Leave not_possible
empty when every wish has a step."""


class Option(BaseModel):
    name: str
    value: str


class SuggestedStep(BaseModel):
    tool: str
    options: list[Option]


class Written(BaseModel):
    """What the model has to send."""

    steps: list[SuggestedStep]
    not_possible: str


def describe_option(name: str, field: dict) -> str:
    if 'enum' in field:
        hint = ' or '.join(f'"{value}"' for value in field['enum'])
    else:
        hint = field.get('description', 'a number' if 'default' in field else 'text')
    return f'{name} ({hint})'


def describe_tool(tool: Tool) -> str:
    fields = tool.options.model_json_schema()['properties']
    line = f'- {tool.name}: {tool.title}, {tool.text}.'
    if fields:
        line += ' Options: ' + '; '.join(describe_option(*field) for field in fields.items()) + '.'
    if tool.gives != 'pdf':
        line += f' Makes {tool.gives}, so only as the last step.'
    if tool.kind != 'pdf' or tool.least > 1:
        line += ' Only as the first step.'
    return line


def suggest_steps(wish: str) -> dict:
    """Steps for a sentence. Nothing runs here, the user gets them to look at."""
    wish = ' '.join(wish.split())
    if not 3 <= len(wish) <= LONGEST:
        raise ValueError(f'say in one or two sentences what you need, up to {LONGEST} letters')
    tools = '\n'.join(describe_tool(tool) for tool in TOOLS.values() if tool.in_workflows)
    written = ask_model(RULES.format(tools=tools), wish, Written)
    steps = [
        {'tool': step.tool, 'options': {option.name: option.value for option in step.options}}
        for step in written.steps
    ]
    return {'steps': steps, 'not_possible': written.not_possible.strip()}
