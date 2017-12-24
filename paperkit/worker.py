from rq import Queue, Worker

from paperkit.jobs import connection

if __name__ == '__main__':
    Worker([Queue('paperkit', connection=connection)], connection=connection).work()
