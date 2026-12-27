"""Pinned public weights. No network access during editing."""
from pathlib import Path
from urllib.request import Request, urlopen
import hashlib
import time
import os
import argparse

ROOT = Path(__file__).resolve().parent
HOME = Path(os.getenv('FRAMEPICK_HOME', str(ROOT / '.local'))).resolve()
WEIGHTS = HOME / 'model'
REV = 'dedd1e35000301332db9d8d769b3c0f9d5af72ad'
BASE = f'https://huggingface.co/onnx-community/siglip2-base-patch16-224-ONNX/resolve/{REV}/'
FILES = {
    'tokenizer.model': (4241003, '61a7b147390c64585d6c3543dd6fc636906c9af3865a5548f27f31aee1d4c8e2'),
    'onnx/vision_model_quantized.onnx': (94553333, '5f2b401c1a4fc095702a5d45348e17ad46c4f87064085365b43c6e8eaa5c0070'),
    'onnx/text_model_quantized.onnx': (283438275, '3a0603d3a00c05a80a6ded4743c16aaac7b1e62cdcc7e362e7ce418659b96400')
}

def digest(path):
    out = hashlib.sha256()
    with path.open('rb') as stream:
        for buf in iter(lambda: stream.read(1048576), b''):
            out.update(buf)
    return out.hexdigest()

def download(name, check_only):
    size, expected = FILES[name]
    dest = WEIGHTS / Path(name).name
    if dest.is_file() and dest.stat().st_size == size and digest(dest) == expected:
        print('Verified', dest.name, flush=True)
        return
    if check_only:
        raise RuntimeError(f'Missing or invalid {dest.name}. Run python models.py')
    temp = dest.with_suffix('.part')
    for attempt in range(5):
        try:
            offset = temp.stat().st_size if temp.exists() else 0
            if offset >= size:
                offset = 0
            print('Download', name, offset, '/',size,flush=True)
            req = Request(BASE + name, headers={'Range': f'bytes={offset}-', 'User-Agent':'Framepick/1.0'})
            with urlopen(req, timeout=75) as res:
                if res.status == 200:
                    offset = 0
                elif not res.headers.get('Content-Range','').startswith(f'bytes {offset}-'):
                    raise OSError('Unexpected download range')
                with temp.open('ab' if offset else 'wb') as dst:
                    while buf := res.read(1048576):
                        offset += len(buf)
                        dst.write(buf)
                        if offset % (20*1048576) < 1048576:
                            print(f'{offset/size:.0%}', flush=True)
            if offset == size and digest(temp) == expected:
                temp.replace(dest)
                print('Verified', dest.name, flush=True)
                return
            raise OSError('Incomplete or invalid download')
        except OSError as error:
            print(str(error),flush=True)
            time.sleep(2 + attempt)
    raise RuntimeError(f'Could not verify {dest.name}')

def prepare(check_only=True):
    WEIGHTS.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        download(name, check_only)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
