from rq import Queue, Worker

from paperkit import log
from paperkit.jobs import connection

if __name__ == '__main__':
    log.setup()
    Worker([Queue('paperkit', connection=connection)], connection=connection).work()
