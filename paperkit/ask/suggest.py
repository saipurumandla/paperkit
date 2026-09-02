from enum import Enum

from pydantic import BaseModel

from paperkit.ask.client import ask_model
from paperkit.catalog import TOOLS, Tool
from paperkit.options import read_options
from paperkit.workflows.model import MOST_STEPS, Step, check_order

LONGEST = 500
RULES = """You put pdf tools in an order for a person who says what should happen with a file.
These are all the tools, every one with its options:

{tools}

Send the steps in the order they have to run. Use only these tools and only as many as the
person asked for. Take an option only when the person said something about it, and never invent
page numbers, names or other values.
For a wish that no tool can do, like a password, a signature or sending an email, use the tool
none, and write in not_possible what it was, in a few words and in the language of the person.
Leave not_possible empty when every wish has a tool."""


class Option(BaseModel):
    name: str
    value: str


# the model can only write one of these names
NAMES = ['none', *(name for name, tool in TOOLS.items() if tool.in_workflows)]
ToolName = Enum('ToolName', {name: name for name in NAMES})


class SuggestedStep(BaseModel):
    tool: ToolName
    options: list[Option]


class Written(BaseModel):
    """What the model has to send."""

    steps: list[SuggestedStep]
    not_possible: str


class Suggestion(BaseModel):
    steps: list[Step]
    not_possible: str
    changed: list[str]


def describe_option(name: str, field: dict) -> str:
    if 'enum' in field:
        hint = ' or '.join(f'"{value}"' for value in field['enum'])
    else:
        hint = field.get('description', 'a number' if 'default' in field else 'text')
    return f'{name} ({hint})'


def describe_tool(tool: Tool) -> str:
    fields = tool.options.model_json_schema()['properties']
    line = f'- {tool.name}: {tool.title}, {tool.text}. Other words: {tool.words}.'
    if fields:
        line += ' Options: ' + '; '.join(describe_option(*field) for field in fields.items()) + '.'
    if tool.only_looks:
        line += ' The file stays the same, other steps can follow.'
    elif tool.gives != 'pdf':
        line += f' Makes {tool.gives}, so only as the last step.'
    if tool.kind != 'pdf' or tool.least > 1:
        line += ' Only as the first step.'
    return line


def check_options(tool: Tool, options: list[Option]) -> tuple[dict[str, str], list[str]]:
    """The options that are right, and what was wrong with the others."""
    good, problems = {}, []
    for option in options:
        try:
            values = {**good, option.name: option.value}
            # what is still missing is for the user to type in
            missing = {name: '-' for name in tool.required if name not in values}
            read_options(tool.options, {**missing, **values})
            good = values
        except ValueError as e:
            problems.append(f'{tool.title}: {e}')
    return good, problems


def check_steps(steps: list[SuggestedStep]) -> tuple[list[Step], list[str]]:
    good, problems = [], []
    for step in steps:
        tool = TOOLS[step.tool.value]
        try:
            if len(good) == MOST_STEPS:
                raise ValueError(f'a workflow can have {MOST_STEPS} steps')
            check_order([*(before.find_tool() for before in good), tool])
        except ValueError as e:
            problems.append(f'{tool.title} is left out: {e}')
            continue
        options, wrong = check_options(tool, step.options)
        good.append(Step(tool=tool.name, options=options))
        problems += wrong
    return good, problems


def suggest_steps(wish: str) -> Suggestion:
    """Steps for a sentence. Nothing runs here, the user gets them to look at."""
    wish = ' '.join(wish.split())
    if not 3 <= len(wish) <= LONGEST:
        raise ValueError(f'say in one or two sentences what you need, up to {LONGEST} letters')
    tools = '\n'.join(describe_tool(tool) for tool in TOOLS.values() if tool.in_workflows)
    written = ask_model(RULES.format(tools=tools), wish, Written)
    wanted = [step for step in written.steps if step.tool.value != 'none']
    steps, changed = check_steps(wanted)
    not_possible = written.not_possible.strip()[:LONGEST]
    if len(wanted) < len(written.steps) and not not_possible:
        not_possible = 'a part of it'
    return Suggestion(steps=steps, not_possible=not_possible, changed=changed)
