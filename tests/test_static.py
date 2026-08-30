import os
import re

from paperkit import app

FOLDER = os.path.join(os.path.dirname(app.__file__), 'static', 'js')


def test_scripts_import_what_is_there():
    texts = {}
    for name in os.listdir(FOLDER):
        with open(os.path.join(FOLDER, name), encoding='utf-8') as f:
            texts[name] = f.read()
    for name, text in texts.items():
        for wanted, source in re.findall(r"import \{([^}]+)\} from '\./([\w-]+\.js)'", text):
            found = re.findall(
                r'export (?:async )?(?:const|class|function) (\w+)', texts.get(source, '')
            )
            missing = {word.strip() for word in wanted.split(',')} - set(found)
            assert not missing, f'{name} needs {missing} from {source}'
