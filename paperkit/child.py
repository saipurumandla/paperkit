import logging
import multiprocessing

from paperkit import settings

log = logging.getLogger('paperkit')
# fork is not safe when the web app has threads
context = multiprocessing.get_context('forkserver')
context.set_forkserver_preload(['paperkit.quick'])


def call(pipe, function, args):
    try:
        pipe.send(('done', function(*args)))
    except ValueError as e:
        pipe.send(('refused', str(e)))


def run(function, *args):
    """Runs the function in its own process, so a bad file cant block the web app."""
    ours, theirs = context.Pipe(duplex=False)
    process = context.Process(target=call, args=(theirs, function, args), daemon=True)
    process.start()
    theirs.close()
    try:
        if not ours.poll(settings.QUICK_SECONDS):
            log.warning('%s stopped after %s seconds', function.__name__, settings.QUICK_SECONDS)
            raise ValueError('this takes too long, try a smaller file')
        state, result = ours.recv()
    except EOFError:
        process.join()
        raise RuntimeError(f'{function.__name__} broke with exit code {process.exitcode}')
    finally:
        process.kill()
        process.join()
        ours.close()
    if state == 'refused':
        raise ValueError(result)
    return result
