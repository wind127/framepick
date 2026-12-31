"""Visual shot retrieval and non-destructive assembly. All times are in seconds."""
from dataclasses import dataclass
from pathlib import Path
from functools import lru_cache
import json
import os

import numpy as np
from PIL import Image
from models import WEIGHTS

FPS = 24

def normalize(x):
    return x / np.maximum(1.e-8, np.linalg.norm(x, axis=-1, keepdims=True))

@lru_cache(maxsize=1)
def encoder(kind):
    # Only keep one tower resident on small laptops.
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = min(4, os.cpu_count() or 2)
    options.inter_op_num_threads = 1
    options.add_session_config_entry('session.intra_op.allow_spinning', '0')
    options.enable_cpu_mem_arena = False
    path = WEIGHTS / f'{kind}_model_quantized.onnx'
    return ort.InferenceSession(str(path), options, providers=['CPUExecutionProvider'])

@lru_cache(maxsize=1)
def tokenizer():
    import sentencepiece
    return sentencepiece.SentencePieceProcessor(model_proto=(WEIGHTS / 'tokenizer.model').read_bytes())

def texts(lines):
    ids = np.zeros((len(lines),64),dtype=np.int64)
    for i, line in enumerate(lines):
        tokens = tokenizer().encode(line.strip().lower())[:63] + [1]
        ids[i, :len(tokens)] = tokens
    vectors = encoder('text').run(['pooler_output'], {'input_ids': ids})[0]
    return normalize(vectors)

def images(frames):
    rgb = [np.asarray(im.convert('RGB').resize((224,224), Image.Resampling.BILINEAR)) for im in frames]
    pixels = np.stack(rgb).astype('float32').transpose(0,3,1,2) / 127.5 - 1.
    vectors = encoder('vision').run(['pooler_output'], {'pixel_values': pixels})[0]
    return normalize(vectors)

def index_video(path: Path, dest: Path, name: str, silent: bool, progress, *, frame_count=None):
    from media import probe, samples
    # New proxies have an exact count. Older callers may supply a 24 fps
    # preview on disk, whose printed duration is rounded to centiseconds.
    if frame_count is None:
        frame_count = round(probe(path)['duration'] * FPS)
    duration = frame_count / FPS
    if duration < 0.5:
        raise ValueError('视频太短，请选择至少 0.5 秒的素材。')
    step = max(0.5, min(2., duration/120), duration/800)
    step = round(step*FPS)/FPS
    times, vectors, batch = [], [], []
    def flush():
        vectors.extend(images(batch))
        batch.clear()
        progress(min(.99, (times[-1]+step)/duration))
    for t, frame in samples(path, step):
        if t >= duration:
            break
        frame.save(dest / f'{len(times)}.jpg', quality=86)
        times.append(round(t,4))
        batch.append(frame)
        if len(batch) == 4:
            flush()
    if batch:
        flush()
    if not times:
        raise ValueError('视频里没有读到可用画面。')
    np.save(dest/'vectors.npy', np.stack(vectors), allow_pickle=False)
    data = dict(name=name, duration=duration, times=times, silent=silent)
    (dest/'info.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    return data

@dataclass
class Source:
    id: str
    duration: float
    times: np.ndarray
    vectors: np.ndarray

    @classmethod
    def load(cls, folder):
        info = json.loads((folder/'info.json').read_text('utf8'))
        return cls(folder.name, info['duration'], np.array(info['times']),
                   np.load(folder/'vectors.npy', allow_pickle=False))

def overlap(a,b):
    if a['id'] != b['id']:
        return 0.
    left = max(a['start'], b['start'])
    right = min(a['start']+a['length'], b['start']+b['length'])
    return max(0., right-left) / min(a['length'], b['length'])

def ranked(sources, query, length):
    # Blend peak and surrounding visual relevance to avoid one-frame flashes.
    candidates = []
    for src in sources:
        scores = src.vectors @ query
        dur = min(length, src.duration)
        times = src.times
        # Rounding a clipped timestamp up can move the final frame past EOF.
        last_frame = np.floor((src.duration-dur)*FPS + 1e-9)
        starts = np.clip(np.rint((times-dur/2)*FPS),0,last_frame)/FPS
        begin, end = np.searchsorted(times, starts-.0001), np.searchsorted(times, starts+dur-.0001)
        sums = np.r_[0.,np.cumsum(scores,dtype=np.float64)]
        means = (sums[end]-sums[begin])/np.maximum(1,end-begin)
        combined = .68*scores + .32*np.where(end>begin,means,scores)
        choices = []
        for j in np.argsort(-combined):
            cut = dict(id=src.id, start=float(starts[j]), length=dur, frame=int(j),
                       score=round(float(combined[j]),5))
            if all(overlap(cut,v)<.48 for v in choices):
                choices.append(cut)
            if len(choices) >= 10:
                break
        candidates.extend(choices)
    return sorted(candidates,key=lambda c:-c['score'])

def assemble(sources, queries, durations, fixed=()):
    # Reserve the most distinct matches first. Reuse is allowed when the
    # alternative would be markedly less relevant or footage is scarce.
    lists = [ranked(sources,q,round(d*FPS)/FPS) for q,d in zip(queries,durations)]
    def margin(i):
        row = lists[i]
        return row[0]['score'] - next((c['score'] for c in row[1:] if c['id'] != row[0]['id']),row[-1]['score'])
    taken = list(fixed)
    results = [None]*len(lists)
    for i in sorted(range(len(lists)),key=margin,reverse=True):
        def utility(c):
            collision = max((overlap(c,t) for t in taken),default=0.)
            return c['score']-.047*collision-.007*min(1.,max(0.,durations[i]-c['length']))
        ordered = sorted(lists[i],key=utility,reverse=True)
        best = ordered[0]
        taken.append(best)
        other_sources, repeats, seen = [], [], set()
        for c in ordered:
            (repeats if c['id'] in seen else other_sources).append(c)
            seen.add(c['id'])
        # Put visually varied options first, retaining nearby moments on long takes.
        options = (other_sources[:4] + sorted(other_sources[4:]+repeats,key=utility,reverse=True))[:12]
        results[i] = options
    return results
