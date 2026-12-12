"""One-use HTTPS database transfer for initial CMS deployment; no database enters Git."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import secrets, subprocess, sqlite3, time, os
root = Path('/opt/congoprime-cms')
target = root / 'data/db.sqlite3'
assert not target.exists(), 'Refusing to overwrite an existing database'
route = '/cms-transfer-' + secrets.token_hex(24)
proxy = Path('/etc/nginx/sites-enabled/congoprime.com').resolve()
snippet = root / 'transfer.conf'
include = 'include /opt/congoprime-cms/transfer.conf;'
original = proxy.read_text()
snippet.write_text('location = ' + route + ' { client_max_body_size 10m; proxy_pass http://127.0.0.1:8084; }\n')
proxy.write_text(original.replace('location / {', include + '\nlocation / {', 1))
subprocess.run(['nginx','-t'],check=True)
subprocess.run(['systemctl','reload','nginx'],check=True)
done = False
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def reply(self, status, body):
        self.send_response(status)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(body.encode())
    def do_GET(self):
        if self.path != route: return self.reply(404,'Not found')
        self.reply(200,'''<h1>Transfer Congo Prime CMS database</h1><p>Select the local blog-cms/db.sqlite3 file.</p><input id="file" type="file"><button onclick="upload()">Transfer database</button><p id="result"></p><script>async function upload(){const f=document.getElementById('file').files[0]; if(!f)return; const r=await fetch(location.pathname,{method:'POST',body:f}); document.getElementById('result').textContent=await r.text();}</script>''')
    def do_POST(self):
        global done
        if self.path != route or done: return self.reply(404,'Not found')
        size = int(self.headers.get('Content-Length','0'))
        if size < 100 or size > 10000000: return self.reply(400,'Invalid size')
        payload = self.rfile.read(size)
        if not payload.startswith(b'SQLite format 3\x00'): return self.reply(400,'Invalid database')
        temp = root / 'data/upload.sqlite3'
        fd = os.open(temp, os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as out: out.write(payload)
        try:
            with sqlite3.connect('file:'+str(temp)+'?mode=ro',uri=True) as db:
                assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
                count = db.execute('SELECT count(*) FROM articles_article').fetchone()[0]
            assert not target.exists()
            temp.rename(target)
            done = True
            self.reply(200,'Database transferred and verified. Articles: '+str(count))
        except Exception:
            temp.unlink(missing_ok=True)
            self.reply(400,'Database validation failed')
server = HTTPServer(('127.0.0.1',8084), Handler)
server.timeout = 5
print('https://congoprime.com'+route, flush=True)
deadline = time.time()+900
try:
    while not done and time.time()<deadline: server.handle_request()
finally:
    server.server_close()
    proxy.write_text(proxy.read_text().replace(include,''))
    subprocess.run(['nginx','-t'],check=True)
    subprocess.run(['systemctl','reload','nginx'],check=True)
    snippet.unlink(missing_ok=True)
    print('Transfer endpoint removed.',flush=True)
