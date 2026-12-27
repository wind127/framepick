"""Bootstrap a private runtime and start the local editor."""
import argparse
import os
import subprocess
import sys
import venv
import time
import webbrowser
from pathlib import Path
from urllib.request import build_opener, ProxyHandler
import threading
import json

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
args = argparse.ArgumentParser()
args.add_argument('--prepare',action='store_true',help='Install dependencies and weights, then exit')
args.add_argument('--open',action='store_true',help='Open the editor in your default browser')
args.add_argument('--port',type=int,default=7854)
opts = args.parse_args()
address = f'http://127.0.0.1:{opts.port}/'
hint = ROOT/'.runtime-root'
default = hint.read_text('utf-8-sig').strip() if hint.exists() else str(ROOT/'.framepick')
runtime = Path(os.getenv('FRAMEPICK_RUNTIME',default)).resolve()
for folder in ('temp','data'):
    (runtime/folder).mkdir(parents=True, exist_ok=True)
os.environ.update(TEMP=str(runtime/'temp'),TMP=str(runtime/'temp'),TMPDIR=str(runtime/'temp'),
                  PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',PIP_DISABLE_PIP_VERSION_CHECK='1',
                  PIP_CACHE_DIR=str(runtime/'pip-cache'),FRAMEPICK_HOME=str(runtime/'data'))
py = runtime/'venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
opener = build_opener(ProxyHandler({}))

def running():
    try:
        with opener.open(address+'api/state',timeout=1) as res:
            obj = json.load(res)
            return bool(obj.get('demo',{}).get('ids'))
    except Exception:
        return False

def browse():
    for _ in range(600):
        if running():
            webbrowser.open(address)
            return
        time.sleep(1)

if not opts.prepare and running():
    print('Framepick is running at',address)
    if opts.open:
        webbrowser.open(address)
    sys.exit(0)
if sys.version_info < (3,10):
    sys.exit('Python 3.10–3.12 x64 required.')
if not py.exists():
    print('Setting up Framepick in',runtime,flush=True)
    venv.create(runtime/'venv',with_pip=True)
requirements = (ROOT/'requirements.txt').read_bytes()
marker = runtime/'venv'/'framepick-requirements.txt'
if not marker.exists() or marker.read_bytes()!=requirements:
    subprocess.run([str(py),'-m','pip','install','-r','requirements.txt'],check=True)
    marker.write_bytes(requirements)
subprocess.run([str(py),'-B','models.py'],check=True)
if not opts.prepare:
    print('Opening the local editor at',address,'\nInitial indexing may take a minute. Press Ctrl+C to stop.',flush=True)
    if opts.open:
        threading.Thread(target=browse,daemon=True).start()
    try:
        sys.exit(subprocess.call([str(py),'-B','app.py','--port',str(opts.port)]))
    except KeyboardInterrupt:
        pass
