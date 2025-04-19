from paperkit import jobs
from paperkit.ask.suggest import describe_tool
from paperkit.catalog import TOOLS


def suggest(client, wish='make it small'):
    return client.post('/api/workflows/suggest', data={'wish': wish})


def steps(*names, not_possible='', **options):
    values = [{'name': name, 'value': value} for name, value in options.items()]
    return {
        'steps': [{'tool': name, 'options': values} for name in names],
        'not_possible': not_possible,
    }


def test_steps_from_a_sentence(client, model):
    model.reply = lambda question: steps('rotate', not_possible=' send it ', angle='180')
    r = suggest(client, 'turn it  around\nand send it')
    assert r.json() == {
        'steps': [{'tool': 'rotate', 'options': {'angle': '180'}}],
        'not_possible': 'send it',
        'changed': [],
    }
    rules, wish = (message['content'] for message in model.questions[0]['messages'])
    assert wish == 'turn it around and send it'
    for tool in TOOLS.values():
        assert (f'- {tool.name}: ' in rules) == tool.in_workflows


def test_what_the_model_knows_about_a_tool():
    assert describe_tool(TOOLS['rotate']) == (
        '- rotate: Rotate, pages that lie on the side. '
        'Other words: turn flip sideways upside down. '
        'Options: angle ("90" or "180" or "270"); pages (like 1,4-6, empty is all pages).'
    )
    assert describe_tool(TOOLS['split']).endswith('Makes zip, so only as the last step.')
    assert describe_tool(TOOLS['merge']).endswith('Only as the first step.')


def test_nothing_runs(client, queue, model):
    model.reply = lambda question: steps('compress')
    assert suggest(client).status_code == 200
    assert not jobs.connection.keys('paperkit:job*')


def test_wrong_sentence(client, model):
    for wish in ('', '  a ', 'x' * 501):
        r = suggest(client, wish)
        assert (r.status_code, 'one or two sentences' in r.json()['error']) == (400, True)
    assert not model.questions


def test_suggest_without_ollama(client):
    r = suggest(client)
    assert (r.status_code, 'not running' in r.json()['error']) == (400, True)
    assert client.get('/workflow').status_code == 200


def test_wrong_steps_are_left_out(client, model):
    model.reply = lambda question: {
        'steps': [
            {'tool': 'rotate', 'options': [{'name': 'angle', 'value': '45'}]},
            {'tool': 'merge', 'options': []},
            {'tool': 'remove', 'options': [{'name': 'folder', 'value': '/etc'}]},
            {'tool': 'split', 'options': [{'name': 'pages', 'value': '2'}]},
            {'tool': 'compress', 'options': []},
        ],
        'not_possible': '',
    }
    answer = suggest(client).json()
    assert answer['steps'] == [
        {'tool': 'rotate', 'options': {}},
        {'tool': 'remove', 'options': {}},
        {'tool': 'split', 'options': {'pages': '2'}},
    ]
    assert answer['changed'] == [
        'Rotate: angle must be 90, 180 or 270',
        'Merge is left out: Merge can only be the first step',
        'Remove pages: folder is not an option of this tool',
        'Compress is left out: Split makes no pdf, so it can only be the last step',
    ]


def test_only_real_tools(client, model):
    model.reply = lambda question: steps('rotate')
    suggest(client)
    names = model.questions[0]['format']['$defs']['ToolName']['enum']
    assert names == ['none'] + [tool.name for tool in TOOLS.values() if tool.in_workflows]
    for name in ('shell', 'password', 'workflow'):
        model.reply = lambda question: steps(name)
        r = suggest(client)
        assert (r.status_code, 'can be read' in r.json()['error']) == (400, True)


def test_wish_without_a_tool(client, model):
    model.reply = lambda question: steps('compress', 'none', not_possible='send an email')
    answer = suggest(client).json()
    assert [step['tool'] for step in answer['steps']] == ['compress']
    assert (answer['not_possible'], answer['changed']) == ('send an email', [])
    model.reply = lambda question: steps('none')
    assert suggest(client).json()['not_possible'] == 'a part of it'


def test_too_many_steps(client, model):
    model.reply = lambda question: steps(*['rotate'] * 13)
    answer = suggest(client).json()
    assert len(answer['steps']) == 12
    assert answer['changed'] == ['Rotate is left out: a workflow can have 12 steps']
