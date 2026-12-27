"""Fewer triangles for paving, kerbs and slats in the street tiles. See README.md.

    python convert.py --scene FOLDER --tiles FOLDER[;FOLDER...] --light FOLDER[;FOLDER...] --out FOLDER
"""
import argparse
import gzip
import json
import time
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import blocks
import boxes
import strips
from book import Book, Edit
from scene import Owners, Scene
from tiles import NONE, Site, Tile, pack_light

HERE = Path(__file__).resolve().parent


def setup(tiles, light, scene, names):
    global SITE, BOOK, OWNERS
    SITE = Site(tiles, light)
    BOOK = Book(SITE)
    OWNERS = Owners(Scene(scene), names) if names else None


def find(numbers):
    out = []
    for i in numbers:
        faces, object = OWNERS.of(Tile(SITE.read(SITE.file(SITE.names[i]))))
        out.append(np.c_[np.full(len(faces), i), faces, object].astype('i4'))
    return np.concatenate(out)


def change(job):
    name, method, rows = job
    edits = defaultdict(Edit)
    method, *kind = method.split()      # "blocks 13": all of them with this kind of joint
    log = METHODS[method](BOOK, rows, edits.__getitem__, **({'joint': int(kind[0])} if kind else {}))
    return name, dict(log), {int(t): e.pack() for t, e in edits.items() if e.n or e.drop or e.keep}


METHODS = {'blocks': blocks.flatten, 'boxes': boxes.shell, 'strips': strips.simplify}


def write(job):
    """One tile with everything that the objects ask of it, and its light coordinates."""
    number, edits, out = job
    page, name = BOOK[number], SITE.names[number]
    n, drop = len(page.pos), np.concatenate([e['drop'] for e in edits])
    stay = np.ones(len(page.faces), bool)
    stay[drop] = False
    more = np.concatenate([e['keep'] for e in edits])       # new faces between corners that were there
    keep = strips.plainly(page, more.ravel()).reshape(-1, 3)
    if not stay.any() and not len(keep) and not any(len(e['faces']) for e in edits):
        # Every stone went to a neighbour: the page wants at least one triangle, this one has no surface.
        stay[drop[0]] = True
        page.faces, page.lit = page.faces.copy(), page.lit.copy()
        page.faces[drop[0]], page.lit[drop[0]] = page.faces[drop[0], 0], page.lit[drop[0], 0]
    # Corners that nothing uses any more go, those that nothing used before stay.
    used = np.zeros(n, bool)
    used[page.faces[stay].ravel()] = used[keep.ravel()] = True
    gone = np.zeros(n, bool)
    gone[page.faces[drop].ravel()] = True
    gone &= ~used
    number_of = np.cumsum(~gone)-1
    kept, add = int((~gone).sum()), np.cumsum([0]+[len(e['pos']) for e in edits])
    old = page.tile
    tile = Tile.__new__(Tile)
    tile.been = True
    both = lambda a, key: np.concatenate([a[~gone]]+[e[key] for e in edits])
    tile.pos, tile.ink, tile.normal = both(page.pos, 'pos'), both(page.ink, 'ink'), both(page.normal, 'normal')
    tile.zero = np.concatenate([old.zero[~gone], np.zeros((add[-1], 3), bool)])
    new = np.concatenate([e['faces']+kept+a for e, a in zip(edits, add)])
    tile.faces = np.concatenate([number_of[page.faces[stay]], number_of[keep].reshape(-1, 3), new]).astype('i4')
    # Distances: from the first corner that has any to the last.
    edges = np.zeros((n, 4), 'u2')
    edges[old.first:old.first+len(old.edges)] = old.edges
    edges = np.concatenate([edges[~gone]]+[e['edges'] for e in edits])
    have = np.flatnonzero(edges.any(1))
    tile.first, tile.edges = (int(have[0]), edges[have[0]:have[-1]+1]) if len(have) else (len(edges), edges[:0])
    tile.light = tile.files = 0
    files = {}
    if page.uv is not None:
        # The copies of corners at the seams of the light that are still needed.
        lit = np.concatenate([page.lit[stay], more])
        want = np.unique(lit[lit >= n])
        at = np.full(len(page.uv), -1)
        at[:n][~gone] = np.arange(kept)
        total = kept+add[-1]
        at[want] = total+np.arange(len(want))
        uv = np.concatenate([page.uv[:n][~gone]]+[e['uv'] for e in edits]+[page.uv[want]])
        lit, plain = at[lit], tile.faces[:len(lit)]
        seam = (lit != plain).any(1)
        tile.light, parts = pack_light(uv, at[page.source[want-n]], np.c_[plain[seam], lit[seam]])
        tile.files = len(parts)
        files = {f'light/{page.base}/uv-{tile.light:08x}-{i}.bin': p for i, p in enumerate(parts)}
    data = tile.pack()
    files[f'props/{SITE.file(name)}'] = data
    for path, content in files.items():
        path = Path(out)/path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    before = len(SITE.read(SITE.file(name)))
    return dict(tile=name, faces=[len(page.faces), len(tile.faces)], corners=[n, len(tile.pos)], bytes=[before, len(data)],
                light=[p for p in files if p.startswith('light')], light_bytes=sum(map(len, files.values()))-len(data))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--scene', required=True, help='folder with site.json and site.raw')
    a.add_argument('--tiles', required=True, help='folders like public/props, the first that has a file gives it')
    a.add_argument('--light', required=True, help='folders like v2 of ubc-lightmaps')
    a.add_argument('--out', required=True, help='gets props/, light/ and log.json')
    a.add_argument('--objects', default=str(HERE/'objects.json'))
    a.add_argument('--only', help='part of the name of an object, several with ;')
    a.add_argument('--jobs', type=int, default=4)
    a = a.parse_args()
    since = time.time()
    said = lambda *text: print(f'{time.time()-since:5.0f} s', *text, flush=True)
    methods = {name: m for m, names in json.loads(Path(a.objects).read_text(encoding='utf8')).items() for name in names}
    if a.only:
        methods = {n: m for n, m in methods.items() if any(p in n for p in a.only.split(';'))}
    names, folders = list(methods), (a.tiles.split(';'), a.light.split(';'))
    site, out = Site(*folders), Path(a.out)
    with ProcessPoolExecutor(a.jobs, initializer=setup, initargs=(*folders, a.scene, names)) as pool:
        rows = np.concatenate(list(pool.map(find, np.array_split(np.arange(len(site.names)), 16*a.jobs))))
    rows = rows[np.argsort(rows[:, 2], kind='stable')]
    said(len(rows), 'triangles of', len(np.unique(rows[:, 2])), 'objects found')
    cut = np.searchsorted(rows[:, 2], np.arange(len(names)+1))
    jobs = [(n, methods[n], rows[x:y, :2]) for n, x, y in zip(names, cut, cut[1:]) if y > x]
    jobs.sort(key=lambda j: -len(j[2]))
    edits, log = defaultdict(list), {}
    with ProcessPoolExecutor(a.jobs, initializer=setup, initargs=(*folders, a.scene, [])) as pool:
        for name, said_of, new in pool.map(change, jobs):
            log[name] = said_of
            for t, e in new.items():
                edits[t].append(e)
        said('objects done,', len(edits), 'tiles to write')
        done = list(pool.map(write, [(t, edits[t], str(out)) for t in sorted(edits)], chunksize=8))
    if sum(x.get('before', 0) for x in log.values()):
        said('left alone, because they have been here before:', sum(x.get('before', 0) for x in log.values()), 'triangles')
    # The lists that count the corners of a tile: what they said is in the tile now.
    changed = {d['tile'] for d in done}
    for path, table, rest in (('paving.bin', site.paving, None), ('thinned.bin', site.thinned['tiles'], site.thinned)):
        left = {k: v for k, v in table.items() if k not in changed}
        if len(left) < len(table):
            if rest:
                rest = {**rest, 'tiles': left, 'version': f'{zlib.crc32(json.dumps(left).encode()):08x}'}
            text = json.dumps(rest or left, separators=(',', ':')).encode()
            (out/'props').mkdir(parents=True, exist_ok=True)
            (out/'props'/path).write_bytes(gzip.compress(text, 9, mtime=0))
    total = lambda key: [sum(d[key][i] for d in done) for i in (0, 1)]
    out.mkdir(parents=True, exist_ok=True)
    (out/'log.json').write_text(json.dumps({'objects': log, 'tiles': done}, ensure_ascii=False, indent=0), encoding='utf8')
    said('triangles', total('faces'), 'corners', total('corners'), 'bytes', total('bytes'), 'light', sum(d['light_bytes'] for d in done))
    said(dict(sum((Counter({k: v for k, v in x.items() if isinstance(v, int)}) for x in log.values()), Counter())))


if __name__ == '__main__':
    main()
