"""Framepick — single-user, localhost only. No external services at runtime."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import unquote
import argparse
import hashlib
import json
import os
import re
import secrets
import shutil

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
import uvicorn

from models import HOME, ROOT, prepare
import media
import engine

BANK = HOME/'media'
OUT = HOME/'exports'
VERSION = '1.0'
MAX_BYTES = 1024**3
ALLOWED = {'.mp4','.m4v','.mov','.webm','.avi','.mkv'}
ID = r'^[0-9a-f]{24}$'
QUEUE = ThreadPoolExecutor(max_workers=1)
JOBS = {}
GUARD = Lock()
sample = {}
PORT = 7854

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False, str_strip_whitespace=True)

class Cut(Strict):
    id: str = Field(pattern=ID)
    start: float = Field(ge=0)
    length: float = Field(ge=.45,le=60)

class Line(Strict):
    text: str = Field(min_length=1,max_length=160)
    length: float = Field(ge=.5,le=60)

class Script(Strict):
    ids: list[str] = Field(min_length=1,max_length=60)
    lines: list[Line] = Field(min_length=1,max_length=40)
    fixed: list[Cut] = Field(default_factory=list,max_length=40)

class Film(Strict):
    cuts: list[Cut] = Field(min_length=1,max_length=40)
    ratio: str = Field(pattern=r'^(16:9|9:16|1:1)$')
    mute: bool = False

def read(path):
    return json.loads(path.read_text(encoding='utf8'))

def info(key):
    if not re.fullmatch(ID,key) or not (BANK/key/'info.json').is_file():
        raise HTTPException(404,'未找到本地素材，请重新导入。')
    return dict(id=key, **read(BANK/key/'info.json'))

def import_video(src, name, key, progress):
    dest = BANK/key
    if (dest/'info.json').is_file():
        return info(key)
    progress('读取素材',.01)
    meta = media.probe(src)
    if meta['duration'] > 1800:
        raise ValueError('单个视频请控制在 30 分钟以内。')
    if shutil.disk_usage(HOME).free < 128*1024**2:
        raise ValueError('素材盘剩余空间不足，请先预留工作空间。')
    with TemporaryDirectory(dir=HOME) as work:
        folder = Path(work)/key
        folder.mkdir()
        path = folder/'play.mp4'
        frames = media.proxy(src, path, lambda f: progress('准备预览', f*.35), source_info=meta)
        engine.index_video(path, folder, name, not meta['audio'],
                           lambda f: progress('AI 正在识别画面', .35+.65*f), frame_count=frames)
        folder.rename(dest)
    return info(key)

def match(data,progress):
    sources = [engine.Source.load(BANK/k) for k in dict.fromkeys(data.ids)]
    progress('理解分镜',.1)
    vectors = engine.texts([r.text for r in data.lines])
    progress('匹配镜头',.7)
    return engine.assemble(sources,vectors,[r.length for r in data.lines],[c.model_dump() for c in data.fixed])

def setup_demo():
    items = []
    spec = read(ROOT/'demo'/'story.json')
    for src in sorted((ROOT/'demo').glob('*.mp4')):
        key = hashlib.sha256(b'demo-v1'+src.read_bytes()).hexdigest()[:24]
        print('Sample',src.name,flush=True)
        items.append(import_video(src,src.name,key,lambda *a:None))
    data = Script(ids=[x['id'] for x in items],lines=spec['lines'])
    fingerprint = hashlib.sha256(data.model_dump_json().encode()).hexdigest()[:16]
    cache = HOME/f'example-{fingerprint}.json'
    if not cache.exists():
        results = match(data,lambda *a:None)
        pending = cache.with_suffix('.partial')
        pending.write_text(json.dumps(results),'utf8')
        pending.replace(cache)
    sample.update(dict(title=spec['title'],ids=data.ids,lines=spec['lines'],results=read(cache),version=fingerprint))

@asynccontextmanager
async def lifespan(app):
    BANK.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    prepare()
    setup_demo()
    yield

app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)

@app.middleware('http')
async def local_only(request: Request, call_next):
    host = request.headers.get('host')
    if host not in {f'127.0.0.1:{PORT}',f'localhost:{PORT}'}:
        return JSONResponse({'detail':'请使用本机地址'},403)
    if request.method not in ('GET','HEAD'):
        if request.headers.get('origin',f'http://{host}') != f'http://{host}' or request.headers.get('x-framepick') != '1':
            return JSONResponse({'detail':'请在本机编辑器内操作'},403)
    response = await call_next(request)
    response.headers['Content-Security-Policy'] = "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob:"
    response.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response

def submit(worker):
    key = secrets.token_hex(12)
    def update(label,fraction):
        JOBS[key] = dict(state='working',label=label,progress=max(0,min(1,float(fraction))))
    def run():
        try:
            result = worker(update)
            JOBS[key] = dict(state='done',result=result)
        except (ValueError,RuntimeError,OSError) as exc:
            msg = str(exc)
            if len(msg)>160 or not re.search('[一-龥]', msg):
                msg = '处理失败。请检查素材文件、磁盘空间和可用内存。'
            JOBS[key] = dict(state='error',error=msg)
        except Exception as exc:
            print('Task failed:', type(exc).__name__,flush=True)
            JOBS[key] = dict(state='error',error='任务未能完成，请检查素材格式或重启服务。')
    with GUARD:
        if len(JOBS)>=100:
            for old in list(JOBS):
                if JOBS[old]['state']!='working':
                    JOBS.pop(old)
                    break
        update('等待处理',0)
        QUEUE.submit(run)
    return {'job':key}

@app.get('/api/state')
def state():
    return dict(version=VERSION,demo=sample,sources=[info(file.parent.name) for file in BANK.glob('*/info.json')])

@app.get('/api/job/{key}')
def job(key:str):
    if key not in JOBS:
        raise HTTPException(404,'任务已结束或服务已重启，请刷新。')
    return JOBS[key]

@app.post('/api/import')
async def upload(request:Request):
    name = unquote(request.headers.get('x-filename','')).replace('\\','/').split('/')[-1]
    suffix = Path(name).suffix.lower()
    if suffix not in ALLOWED or len(name)>255:
        raise HTTPException(400,'请导入 MP4、MOV、M4V、MKV、WebM 或 AVI 文件。')
    size = request.headers.get('content-length','')
    if not size.isdigit() or not 1<=int(size)<=MAX_BYTES:
        raise HTTPException(413,'请检查文件是否为空，单个文件上限为 1 GB。')
    if shutil.disk_usage(HOME).free < 2*int(size)+128*1024**2:
        raise HTTPException(413,'素材盘剩余空间不足，建议预留文件大小的两倍。')
    tmp = TemporaryDirectory(dir=HOME)
    src = Path(tmp.name)/('source'+suffix)
    # Reimporting should rebuild truncated previews without breaking old timelines.
    h = hashlib.sha256(b'user-v2')
    total = 0
    try:
        with src.open('xb') as out:
            async for chunk in request.stream():
                total += len(chunk)
                if total>int(size):
                    raise HTTPException(413,'文件大小与声明不符。')
                h.update(chunk)
                out.write(chunk)
        if total!=int(size):
            raise HTTPException(400,'文件传输不完整，请重试。')
        def do_import(progress):
            with tmp:
                return import_video(src,name,h.hexdigest()[:24],progress)
        return submit(do_import)
    except BaseException:
        tmp.cleanup()
        raise

@app.post('/api/match')
def find(data:Script):
    for key in data.ids:
        info(key)
    return submit(lambda fn:match(data,fn))

@app.post('/api/export')
def export(data:Film):
    parts = []
    for c in data.cuts:
        meta = info(c.id)
        if c.start+c.length>meta['duration']+.001:
            raise HTTPException(400,'选段超出原片长度，请调整入点或时长。')
        parts.append((BANK/c.id/'play.mp4',c.start,c.length))
    name = secrets.token_hex(12)+'.mp4'
    def render(progress):
        media.render(parts,OUT/name,data.ratio,data.mute,lambda f:progress('正在合成 MP4',f))
        return {'url':'/exports/'+name}
    return submit(render)

def safe_media(path):
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path)

@app.get('/media/{key}/{asset}')
def asset(key:str,asset:str):
    if not re.fullmatch(ID,key) or not re.fullmatch(r'play\.mp4|[0-9]{1,5}\.jpg',asset):
        raise HTTPException(404)
    return safe_media(BANK/key/asset)

@app.get('/exports/{name}')
def exported(name:str):
    if not re.fullmatch(r'[a-f0-9]{24}\.mp4',name):
        raise HTTPException(404)
    return safe_media(OUT/name)

app.mount('/',StaticFiles(directory=ROOT/'web',html=True),name='editor')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=PORT)
    PORT=p.parse_args().port
    print(f'Framepick  http://127.0.0.1:{PORT}/',flush=True)
    uvicorn.run(app,host='127.0.0.1',port=PORT,access_log=False)
