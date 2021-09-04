import logging
import os
import shutil
import threading
import time

from paperkit import settings
from paperkit.work import PREFIX

HOUR = 60 * 60
log = logging.getLogger('paperkit')


def delete_old_files():
    oldest = time.time() - settings.KEEP_HOURS * HOUR
    for name in os.listdir(settings.FOLDER):
        path = os.path.join(settings.FOLDER, name)
        try:
            if name.startswith(PREFIX) and os.path.getmtime(path) < oldest:
                shutil.rmtree(path)
        except OSError as e:
            log.warning('cant delete %s: %s', path, e)


def clean_forever():
    while True:
        delete_old_files()
        time.sleep(HOUR)


def start():
    threading.Thread(target=clean_forever, daemon=True).start()
