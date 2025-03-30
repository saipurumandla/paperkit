from paperkit import jobs
from paperkit.ask.suggest import describe_tool
from paperkit.catalog import TOOLS


def suggest(client, wish='make it small'):
    return client.post('/api/workflows/suggest', data={'wish': wish})


def steps(*names, missing='', **options):
    values = [{'name': name, 'value': value} for name, value in options.items()]
    return {'steps': [{'tool': name, 'options': values} for name in names], 'not_possible': missing}


def test_steps_from_a_sentence(client, model):
    model.reply = lambda question: steps('rotate', missing=' send it ', angle='180')
    r = suggest(client, 'turn it  around\nand send it')
    assert r.json() == {
        'steps': [{'tool': 'rotate', 'options': {'angle': '180'}}],
        'not_possible': 'send it',
    }
    rules, wish = (message['content'] for message in model.questions[0]['messages'])
    assert wish == 'turn it around and send it'
    for tool in TOOLS.values():
        assert (f'- {tool.name}: ' in rules) == tool.in_workflows


def test_what_the_model_knows_about_a_tool():
    assert describe_tool(TOOLS['rotate']) == (
        '- rotate: Rotate, pages that lie on the side. Options: angle ("90" or "180" or "270"); '
        'pages (like 1,4-6, empty is all pages).'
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
