import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from service import initialize, handle, Conflict

ROOT = Path(__file__).resolve().parent
FILES = {'/': ('index.html','text/html'), '/app.js': ('app.js','text/javascript'),
         '/style.css': ('style.css','text/css')}


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload, mime='application/json'):
        body = payload if isinstance(payload,bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in FILES:
            return self.reply(404,{'error':'Unknown file'})
        name,mime = FILES[self.path]
        self.reply(200,(ROOT/name).read_bytes(),mime)

    def do_POST(self):
        host = '127.0.0.1:'+str(self.server.server_port)
        if self.headers.get('Host')!=host or self.headers.get('Origin','http://'+host)!='http://'+host:
            return self.reply(403,{'error':'Open the local server URL.'})
        if self.path!='/api' or self.headers.get_content_type()!='application/json':
            return self.reply(400,{'error':'Use JSON at /api.'})
        try:
            size = int(self.headers.get('Content-Length',0))
            if not 0<size<=4096:
                raise ValueError('Invalid request size.')
            self.reply(200,handle(self.server.db,json.loads(self.rfile.read(size))))
        except Conflict as exc:
            self.reply(409,{'error':str(exc)})
        except (ValueError,TypeError,RecursionError) as exc:
            self.reply(400,{'error':str(exc)})
        except Exception:
            self.reply(500,{'error':'Database unavailable. Refresh before retrying.'})


def create(path,port=8031):
    initialize(path)
    server = ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.db = path
    return server


if __name__=='__main__':
    with create(ROOT/'bookings.sqlite3') as server:
        print('Open http://127.0.0.1:8031/')
        server.serve_forever()
