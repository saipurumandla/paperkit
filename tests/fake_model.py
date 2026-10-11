"""A web server that answers like ollama, so no test needs a real model."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def answer(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.answer({'models': [{'model': name} for name in self.server.models]})

    def do_POST(self):
        size = int(self.headers['Content-Length'])
        question = json.loads(self.rfile.read(size))
        self.server.questions.append(question)
        # ollama adds latest alone
        if not {question['model'], question['model'] + ':latest'} & set(self.server.models):
            return self.answer({'error': 'model not found'}, 404)
        if self.server.broken:
            return self.answer({'error': 'model runner has stopped'}, 500)
        answer = self.server.reply(question)
        text = answer if isinstance(answer, str) else json.dumps(answer)
        message = {'role': 'assistant', 'content': text}
        self.answer({'message': message, 'done': True, 'done_reason': self.server.reason})

    def log_message(self, *args):
        pass


def start(models):
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.models = models
    server.questions = []
    server.reason = 'stop'
    server.broken = False
    server.reply = lambda question: {}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
