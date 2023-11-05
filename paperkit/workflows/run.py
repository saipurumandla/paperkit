import os
import time
from typing import Any, Callable, Dict, List

from paperkit.files import user_message
from paperkit.quick import QUICK_TOOLS
from paperkit.slow import SLOW_TOOLS
from paperkit.tools import open_pdf
from paperkit.tools.common import Progress
from paperkit.workflows.model import Step, Workflow

# path -> name for the user
Files = Dict[str, str]
Report = Dict[str, Any]


def run_step(step: Step, files: Files, folder: str, progress: Progress) -> str:
    name, options = step.find_tool().name, step.read_options()
    try:
        if name in QUICK_TOOLS:
            return QUICK_TOOLS[name](files, folder, options)
        return SLOW_TOOLS[name](files, folder, options, progress)
    except ValueError as e:
        raise ValueError(user_message(e, files))


def describe(output: str) -> Report:
    pages = len(open_pdf(output).pages) if output.endswith('.pdf') else 0
    return {'state': 'done', 'result': output, 'size': os.path.getsize(output), 'pages': pages}


def new_report(step: Step) -> Report:
    chosen = ', '.join(str(value) for value in step.options.values())
    return {'title': step.find_tool().title, 'chosen': chosen[:100], 'state': 'waiting',
            'progress': ''}


def run_workflow(files: Files, folder: str, workflow: Workflow,
                 show: Callable[[List[Report]], None]) -> str:
    """Stops at the first step that fails. Show gets all reports when something changes."""
    upload = list(files.values())[0] if files else 'page.pdf'
    reports = [new_report(step) for step in workflow.steps]
    for number, (step, report) in enumerate(zip(workflow.steps, reports), 1):
        def progress(done: int, total: int) -> None:
            report['progress'] = f'{done}/{total}'
            show(reports)
        report['state'] = 'running'
        show(reports)
        start = time.monotonic()
        place = os.path.join(folder, f'step-{number}')
        os.mkdir(place)
        try:
            files = {run_step(step, files, place, progress): upload}
            report.update(describe(list(files)[0]), seconds=round(time.monotonic() - start, 1))
        except Exception as e:
            report['state'] = 'failed'
            show(reports)
            if isinstance(e, ValueError):
                raise ValueError(f'step {number}, {report["title"]}: {e}')
            raise
        show(reports)
    return reports[-1]['result']
