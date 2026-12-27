"""The published street objects: which files the page loads, and their bytes.

public/ of the main checkout can lag behind the branch, so every file is compared with the commit; what differs is
taken out of git once into <work>/live. local.json beside this file (not in the repository) names the folders:
  public     public/ of the main checkout          work     a folder of its own, 800 MB
  inventory  things.json, names.json, w/pieces.npz, w/comps.npz of the inventory of all things in the tiles
  ground     npz with t, the triangles of the ground as it is drawn (site25.in_ground), for merge.py
  cache      props-cache with site.json and site.raw     models   finished models, <kind>.json with at and like
  browser, modules   for sheet.mjs

Steps: gather joins shapes units merge kinds near cut late place prove write sheet."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
    os.environ.setdefault(_k, '1')
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent/'ground25'))
LOCAL = json.loads((HERE/'local.json').read_text(encoding='utf8'))
PUBLIC, WORK, INV = (Path(LOCAL[k]) for k in ('public', 'work', 'inventory'))
NEW = 900                                      # tiles with this column or more were added in 2025


def listing():
    """{path below public/: (blob, size)} of the commit"""
    out = {}
    for l in subprocess.run(['git', '-C', str(ROOT), 'ls-tree', '-r', '-l', 'HEAD', 'public/props'], check=True, capture_output=True, text=True).stdout.splitlines():
        a, p = l.split('\t')
        out[p[7:]] = a.split()[2], int(a.split()[3])
    return out


def collect():
    """<work>/live.json: where every file of the commit lies"""
    where, live = {}, WORK/'live'
    for p, (blob, size) in listing().items():
        for f in (PUBLIC/p, live/p):
            if f.is_file() and f.stat().st_size == size:
                b = f.read_bytes()
                if hashlib.sha1(b'blob %d\0' % len(b)+b).hexdigest() == blob:
                    break
        else:
            f = live/p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(subprocess.run(['git', '-C', str(ROOT), 'cat-file', 'blob', blob], check=True, capture_output=True).stdout)
        where[p] = str(f)
    (WORK/'live.json').write_text(json.dumps(where), encoding='utf8')
    return where


_where = None


def read(path):
    global _where
    if _where is None:
        f = WORK/'live.json'
        _where = json.loads(f.read_text(encoding='utf8')) if f.is_file() else collect()
    b = Path(_where[path]).read_bytes()
    return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b


def tiles():
    """every object file the page loads: path, tier, key, column, box"""
    cells = json.loads(read('props/cells/index.json'))
    out = []
    for tier, i, j, *q in json.loads(read('props/index.json')):
        key = f'{tier}_{i}_{j}'
        for n, b in enumerate(cells[key]) if key in cells else [(None, q)]:
            out.append(dict(path=f'props/{key}.bin' if n is None else f'props/cells/{key}_{n}.bin', tier=tier, col=max(i, j), box=b[:4]))
    return out
