"""Local preview or a loopback backend behind a corporate authenticated HTTPS proxy."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from survey_package import SURVEY, validate

parser = argparse.ArgumentParser()
parser.add_argument('--port',type=int,default=18770)
parser.add_argument('--local-preview',action='store_true')
args = parser.parse_args()
origin = os.environ.get('SURVEY_ORIGIN', f'http://127.0.0.1:{args.port}')
if not args.local_preview and not os.environ.get('NURLINT_GITLAB_TOKEN'):
    parser.error('Set server-side NURLINT_GITLAB_TOKEN or use --local-preview')
if args.local_preview and origin != f'http://127.0.0.1:{args.port}':
    parser.error('Local builds are available only on loopback')
api = 'https://gitlab.o.kg/api/v4/projects/android%2Fnurlint'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args): return None


def gitlab(path, payload=None, binary=False):
    request = Request(api+path, data=json.dumps(payload).encode() if payload else None,
                      headers={'PRIVATE-TOKEN':os.environ['NURLINT_GITLAB_TOKEN'],'Content-Type':'application/json'})
    with build_opener(NoRedirect).open(request, timeout=30) as response:
        return response.read() if binary else json.load(response)


jobs = {}; lock = threading.Lock(); scratch = tempfile.TemporaryDirectory(); directory = Path(scratch.name)


def build(key, ballot):
    try:
        if args.local_preview:
            with (directory/(key+'.log')).open('w') as log:
                subprocess.run([sys.executable,Path(__file__).with_name('survey_package.py'), directory/(key+'.zip')],
                               input=json.dumps(ballot),text=True,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1800)
        else:
            run = gitlab('/pipeline',{'ref':'tools/rule-survey','variables':[{'key':'SURVEY_ANSWERS','variable_type':'env_var','value':json.dumps(ballot)}]})
            for _ in range(360):
                pipeline = gitlab(f"/pipelines/{int(run['id'])}")
                if pipeline['status']=='success': break
                if pipeline['status'] in ('failed','canceled','skipped','manual'): raise ValueError('Pipeline: '+pipeline['status'])
                time.sleep(5)
            else: raise ValueError('Истекло время ожидания GitLab CI.')
            task = next(j for j in gitlab(f"/pipelines/{int(run['id'])}/jobs") if j['name']=='survey-package' and j['status']=='success')
            (directory/(key+'.zip')).write_bytes(gitlab(f"/jobs/{int(task['id'])}/artifacts/profile.zip",binary=True))
        result='ready'
    except Exception as exc:
        print(f'{key}: {type(exc).__name__}: {exc}',file=sys.stderr,flush=True)
        result='failed'
    with lock: jobs[key]=(result,time.time())


class Handler(BaseHTTPRequestHandler):
    def log_request(self,*args): pass  # The unguessable result URL is private to its caller.

    def send(self, status, body, kind='application/json'):
        self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Cache-Control','no-store'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Content-Length',str(len(body)))
        if kind=='application/zip': self.send_header('Content-Disposition','attachment; filename="quality-profile.zip"')
        self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') != urlsplit(origin).netloc: return self.send(403,b'{}')
        if self.path=='/': return self.send(200,(SURVEY.parent/'index.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/versions.json': return self.send(200,(SURVEY/'versions.json').read_bytes())
        if self.path=='/api/mode': return self.send(200,json.dumps({'mode':'local' if args.local_preview else 'gitlab'}).encode())
        parts=self.path.split('/')
        if len(parts) not in (4,5) or parts[1:3]!=['api','builds']: return self.send(404,b'{}')
        key=parts[3]
        with lock: record=jobs.get(key)
        if not record: return self.send(404,b'{}')
        if len(parts)==5:
            if record[0]!='ready' or parts[4]!='download': return self.send(404,b'{}')
            return self.send(200,(directory/(key+'.zip')).read_bytes(),'application/zip')
        self.send(200,json.dumps({'status':record[0]}).encode())

    def do_POST(self):
        if self.path!='/api/builds' or self.headers.get('Host')!=urlsplit(origin).netloc or self.headers.get('Origin')!=origin or self.headers.get_content_type()!='application/json': return self.send(403,b'{}')
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=96000: return self.send(413,b'{}')
            ballot=validate(json.loads(self.rfile.read(size)))
        except (KeyError,ValueError,TypeError): return self.send(400,b'{}')
        with lock:
            for k,(status,at) in list(jobs.items()):
                if status!='running' and time.time()-at>86400:
                    del jobs[k]; (directory/(k+'.zip')).unlink(missing_ok=True); (directory/(k+'.log')).unlink(missing_ok=True)
            if len(jobs)>=100 or sum(x[0]=='running' for x in jobs.values())>=2: return self.send(429,b'{}')
            key=secrets.token_urlsafe(24); jobs[key]=('running',time.time())
        threading.Thread(target=build,args=(key,ballot),daemon=True).start()
        self.send(202,json.dumps({'url':'/api/builds/'+key}).encode())


ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
