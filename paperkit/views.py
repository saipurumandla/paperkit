import json
import os

NAME = 'view.json'


def save_view(folder, data):
    """A tool can leave data here, the result page shows it before the download."""
    with open(os.path.join(folder, NAME), 'w') as f:
        json.dump(data, f)


def load_view(folder):
    with open(os.path.join(folder, NAME)) as f:
        return json.load(f)
