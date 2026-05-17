import json
import os
import re
import shutil
import subprocess
from typing import NamedTuple

from paperkit import settings

MOST_PROBLEMS = 20


class Problem(NamedTuple):
    text: str
    clause: str
    count: int
    page: int | None


class Report(NamedTuple):
    program: str
    passed: bool
    rules: int
    problems: list[Problem]
    failed: int = 0


def find_page(context: str) -> int | None:
    page = re.search(r'/pages\[(\d+)\]', context)
    return int(page[1]) + 1 if page else None


def read_report(text: str) -> Report:
    report = json.loads(text)['report']
    result = report['jobs'][0]['validationResult'][0]
    details = result['details']
    problems = []
    for rule in details['ruleSummaries'][:MOST_PROBLEMS]:
        check = (rule.get('checks') or [{}])[0]
        problems.append(
            Problem(
                check.get('errorMessage') or rule['description'],
                rule['clause'],
                rule['failedChecks'],
                find_page(check.get('context', '')),
            )
        )
    version = report['buildInformation']['releaseDetails'][0]['version']
    rules = details['passedRules'] + details['failedRules']
    return Report(
        f'veraPDF {version}', result['compliant'], rules, problems, details['failedRules']
    )


def run_verapdf(name: str, flavour: str) -> Report | None:
    """None when veraPDF is not here or did not get to an end."""
    if not shutil.which('verapdf'):
        return None
    # an uploaded file has no .pdf at the end
    args = ['verapdf', '--nonpdfext', '--format', 'json', '--flavour', flavour, '--loglevel', '0']
    # it leaves its log files behind, this way they go with the job
    env = dict(os.environ, JAVA_OPTS='-Djava.io.tmpdir=' + os.path.dirname(os.path.abspath(name)))
    try:
        done = subprocess.run(
            [*args, '--maxfailuresdisplayed', '1', name],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            env=env,
            timeout=settings.PROGRAM_SECONDS,
        )
        return read_report(done.stdout.decode('utf-8', 'replace'))
    except (subprocess.TimeoutExpired, ValueError, LookupError):
        return None


def check_pdfa(name: str) -> Report | None:
    return run_verapdf(name, '2b')
