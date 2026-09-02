from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from paperkit.catalog import TOOLS, Tool
from paperkit.options import Options, read_options

MOST_STEPS = 12


class Step(BaseModel):
    model_config = ConfigDict(extra='forbid')
    tool: str
    options: dict[str, Any] = {}

    def find_tool(self) -> Tool:
        tool = TOOLS.get(self.tool.replace('-', '_'))
        if tool is None:
            raise ValueError(f'there is no tool with the name "{self.tool[:40]}"')
        if not tool.in_workflows:
            raise ValueError(
                f'{tool.title} needs a password or a key and does not work in a workflow'
            )
        return tool

    def read_options(self) -> Options:
        return read_options(self.find_tool().options, self.options)


class Workflow(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field('', max_length=60)
    steps: list[Step] = Field(min_length=1, max_length=MOST_STEPS)


def check_order(tools: list[Tool]) -> None:
    for before, tool in zip(tools, tools[1:]):
        if before.gives != 'pdf' and not before.only_looks:
            raise ValueError(f'{before.title} makes no pdf, so it can only be the last step')
        if tool.kind != 'pdf' or tool.least > 1:
            raise ValueError(f'{tool.title} can only be the first step')


def read_workflow(text: str) -> Workflow:
    """Reads the json of a workflow and checks every tool and option in it."""
    try:
        workflow = Workflow.model_validate_json(text)
    except ValidationError as e:
        if e.errors()[0]['type'] == 'too_long':
            raise ValueError(f'a workflow can have {MOST_STEPS} steps') from None
        raise ValueError(
            'a workflow is json, like {"steps": [{"tool": "rotate", "options": {"angle": 90}}]}'
        ) from None
    tools = []
    for number, step in enumerate(workflow.steps, 1):
        try:
            tools.append(step.find_tool())
            step.read_options()
        except ValueError as e:
            raise ValueError(f'step {number}: {e}') from None
    check_order(tools)
    return workflow
