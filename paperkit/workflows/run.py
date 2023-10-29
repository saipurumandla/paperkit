import os
from typing import Dict

from paperkit.files import user_message
from paperkit.quick import QUICK_TOOLS
from paperkit.slow import SLOW_TOOLS
from paperkit.tools.common import Progress
from paperkit.workflows.model import Step, Workflow

# path -> name for the user
Files = Dict[str, str]


def run_step(step: Step, files: Files, folder: str) -> str:
    name, options = step.find_tool().name, step.read_options()
    try:
        if name in QUICK_TOOLS:
            return QUICK_TOOLS[name](files, folder, options)
        return SLOW_TOOLS[name](files, folder, options, None)
    except ValueError as e:
        raise ValueError(user_message(e, files))


def run_workflow(files: Files, folder: str, workflow: Workflow, progress: Progress) -> str:
    upload = list(files.values())[0] if files else 'page.pdf'
    output = ''
    for number, step in enumerate(workflow.steps, 1):
        progress(number - 1, len(workflow.steps))
        place = os.path.join(folder, f'step-{number}')
        os.mkdir(place)
        output = run_step(step, files, place)
        files = {output: upload}
    return output
