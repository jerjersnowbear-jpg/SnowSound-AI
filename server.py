"""Local-only SnowSound prototype. No third-party Python packages required."""
import json, os, re, secrets, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
BASE = os.environ.get('ACE_URL', 'http://127.0.0.1:8001').rstrip('/')
TOKEN = os.environ.get('ACE_API_KEY', '')
ROOT = Path(__file__).parent
HOST, PORT = '127.0.0.1', 8765
JOBS, AUDIO, LOCK = {}, {}, Lock()

def upstream(path, body=None):
    headers = {'Accept': 'application/json'}
    if TOKEN: headers['Authorization'] = 'Bearer ' + TOKEN
    if body is not None: headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(), headers=headers)
    return urllib.request.urlopen(req, timeout=35)

def ace(path, body=None):
    with upstream(path, body) as r: result = json.load(r)
    if result.get('code') != 200: raise RuntimeError('Music engine returned an error')
    return result['data']

def validate(d):
    if not isinstance(d, dict): raise ValueError('Expected a JSON object')
    prompt = str(d.get('prompt','')).strip(); lyrics = str(d.get('lyrics','')).strip()
    duration = int(d.get('duration',30)); bpm = int(d.get('bpm',100))
    if not 10 <= duration <= 180 or not 30 <= bpm <= 300 or not prompt or len(prompt)>2000 or len(lyrics)>10000: raise ValueError('Check prompt, lyrics, duration and tempo')
    mode = d.get('mode','custom'); fmt = d.get('format','mp3')
    if mode not in ('custom','idea','instrumental') or fmt not in ('mp3','wav','flac'): raise ValueError('Invalid mode or format')
    if mode == 'custom' and not lyrics: raise ValueError('Enter lyrics or choose idea/instrumental mode')
    payload = {'prompt':prompt,'lyrics':lyrics if mode=='custom' else '[Instrumental]' if mode=='instrumental' else '', 'audio_duration':duration,'bpm':bpm,'key_scale':str(d.get('key',''))[:30], 'audio_format':fmt,'batch_size':1,'thinking':mode!='instrumental'}
    if mode=='idea': payload.update(sample_mode=True,sample_query=prompt)
    return payload

def safe_audio_url(value):
    u=urllib.parse.urlsplit(value)
    if u.scheme or u.netloc or u.path!='/v1/audio' or u.fragment or not urllib.parse.parse_qs(u.query).get('path'): raise ValueError('Unexpected engine audio URL')
    return u.path+'?'+u.query

class Handler(BaseHTTPRequestHandler):
    def send_json(self,status,data):
        raw=json.dumps(data).encode(); self.send_response(status); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(raw)
    def allowed(self):
        return self.headers.get('Host')==f'{HOST}:{PORT}' and self.headers.get('Origin') in (None,f'http://{HOST}:{PORT}')
    def do_POST(self):
        if not self.allowed(): return self.send_json(403,{'error':'Local origin required'})
        if self.path!='/api/jobs': return self.send_json(404,{'error':'Not found'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=65536 or self.headers.get('Content-Type','').split(';')[0]!='application/json': raise ValueError('Invalid request body')
            payload=validate(json.loads(self.rfile.read(n)))
            data=ace('/release_task',payload); jid=secrets.token_urlsafe(18)
            with LOCK: JOBS[jid]={'task':data['task_id'],'settings':payload}
            self.send_json(201,{'id':jid,'status':'queued'})
        except (ValueError,TypeError) as e: self.send_json(400,{'error':str(e)})
        except Exception: self.send_json(502,{'error':'ACE-Step unavailable or rejected request. Check engine server and configuration.'})
    def do_GET(self):
        if not self.allowed(): return self.send_json(403,{'error':'Local origin required'})
        if self.path=='/':
            raw=(ROOT/'index.html').read_bytes(); self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(raw))); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(raw); return
        m=re.fullmatch(r'/api/jobs/([\w-]+)',self.path)
        if m:
            with LOCK: job=JOBS.get(m[1])
            if not job: return self.send_json(404,{'error':'Job not found; server restart clears job history'})
            try:
                records=ace('/query_result',{'task_id_list':[job['task']]}); record=next((r for r in records if r.get('task_id')==job['task']),None)
                if not record: return self.send_json(200,{'status':'running'})
                status=record['status']
                if status==0: return self.send_json(200,{'status':'running'})
                if status==2: return self.send_json(200,{'status':'failed'})
                if status!=1: raise RuntimeError('Unexpected engine status')
                result=record['result']; result=json.loads(result) if isinstance(result,str) else result
                tracks=[]
                for i,t in enumerate(result):
                    if not t.get('file') or t.get('status',1)!=1: continue
                    path=safe_audio_url(t['file']); key=m[1]+'_'+str(i)
                    with LOCK: AUDIO[key]=(path,job['settings']['audio_format'])
                    tracks.append({'audio':'/api/audio/'+key,'metadata':t.get('metas',{}),'model':t.get('dit_model'),'seed':t.get('seed_value'),'lyrics':t.get('lyrics')})
                return self.send_json(200,{'status':'complete' if tracks else 'failed','tracks':tracks,'settings':job['settings']})
            except Exception: return self.send_json(502,{'error':'Could not read engine result. Retry status.'})
        m=re.fullmatch(r'/api/audio/([\w-]+)',self.path)
        if m:
            with LOCK: entry=AUDIO.get(m[1])
            if not entry: return self.send_json(404,{'error':'Audio not found'})
            path,fmt=entry
            try:
                with upstream(path) as r: raw=r.read(80*1024*1024+1)
                if len(raw)>80*1024*1024: raise ValueError('Audio exceeds prototype size limit')
            except Exception: return self.send_json(502,{'error':'Audio unavailable'})
            self.send_response(200); self.send_header('Content-Type',{'mp3':'audio/mpeg','wav':'audio/wav','flac':'audio/flac'}[fmt]); self.send_header('Content-Length',str(len(raw))); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers(); self.wfile.write(raw); return
        self.send_json(404,{'error':'Not found'})

if __name__=='__main__':
    print(f'SnowSound AI: http://{HOST}:{PORT} | engine: {BASE}',flush=True)
    ThreadingHTTPServer((HOST,PORT),Handler).serve_forever()
