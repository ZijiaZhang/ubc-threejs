"""Several overlays into one, and whether it is sound. all.sh uses it.

    python overlay.py key SITE FILE ...              a word that changes when the site or one of the files changes
    python overlay.py join OUT SITE LAYER ...        OUT/public and /src from the layers, a later one wins; what is as in SITE stays out
    python overlay.py check OUT SITE                 only changed files, lists, sizes, checksums and tables fit; ends with 1 if not
SITE: public folder, or several, best first."""
import hashlib
import json
import shutil
import sys
import zlib
from pathlib import Path
from scene import *

TOOK = ('public', 'src')


def plain(b):
    return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b


def of_site(site, sub, name):
    """the file of the site that an overlay file stands for, or None"""
    for p in site.layers:
        q = p/name if sub == 'public' else p/'../src'/name
        if q.is_file():
            return q
    q = TOOLS.parent/'src'/name
    return q if sub == 'src' and q.is_file() else None


def key(site, files):
    s = hashlib.sha1()
    for p in site.layers:
        for part in ('ground', 'props', 'beds', 'trees/cells', 'buildings', 'finishes/street-lamps.json', 'places.json', 'shore/ground', 'shore/index.json'):
            for q in sorted((p/part).rglob('*')) if (p/part).is_dir() else [p/part]:
                if q.is_file():
                    a = q.stat(); s.update(f'{q.relative_to(p).as_posix()} {a.st_size} {a.st_mtime_ns}\n'.encode())
    for f in files:
        for q in sorted(Path(f).glob('*')) if Path(f).is_dir() else [Path(f)]:
            if q.is_file():
                s.update(q.name.encode()+q.read_bytes())
            elif not q.exists():
                s.update(str(f).encode())                    # a word of an earlier step
    print(s.hexdigest()[:16])


def join(out, site, layers):
    for sub in TOOK:
        if (out/sub).exists():
            shutil.rmtree(out/sub)
    n = same = 0
    last = {}
    for l in layers:
        for sub in TOOK:
            for p in sorted((Path(l)/sub).rglob('*')):
                if p.is_file():
                    last[sub, p.relative_to(Path(l)/sub).as_posix()] = p
    for (sub, name), p in last.items():
        b, old = p.read_bytes(), of_site(site, sub, name)
        if old is not None and plain(old.read_bytes()) == plain(b):
            same += 1
            continue
        q = out/sub/name
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(b); n += 1
    print(n, 'files,', same, 'as on the site left out')


def check(out, site):
    new, bad, note = Site(f'{out/"public"};'+';'.join(map(str, site.layers))), [], []
    def ok(good, *what):
        if not good:
            bad.append(' '.join(map(str, what)))
    files = sorted((sub, p.relative_to(out/sub).as_posix(), p) for sub in TOOK for p in (out/sub).rglob('*') if p.is_file())
    listed, count, most, sunk = {f['path']: f for f in new.tiles()}, {}, {}, 0
    old_tiles, more = {f['path']: f for f in site.tiles()}, []
    for sub, name, p in files:
        old = of_site(site, sub, name)
        b = p.read_bytes()
        part = name.rsplit('/', 1)[0] if '/' in name else sub
        count[part] = count.get(part, 0)+1
        if old is None:
            ok(name in listed, name, 'is new and in no list'); more.append(name)
            continue
        a = old.read_bytes()
        ok(plain(a) != plain(b), name, 'is as on the site')
        ok((a[:2] == b'\x1f\x8b') == (b[:2] == b'\x1f\x8b'), name, 'is packed in another way')
        a, b = plain(a), plain(b)
        kind = None
        if name.startswith('ground/cells/SEC'):
            A, B, kind = codec.Cell(a), codec.Cell(b), 'ground'
            ok(A.n == B.n and np.array_equal(A.index, B.index) and np.array_equal(A.kind, B.kind), name, 'has other faces')
        elif name in listed or name.startswith('buildings/VBL'):
            A, B, kind = codec.Tile(a), codec.Tile(b), 'objects' if name in listed else 'buildings'
            if A.n != B.n or not np.array_equal(A.index, B.index):
                note.append(name+' has other faces')
                continue
        elif name.startswith('trees/cells/'):
            A, B, kind = codec.Plants(a), codec.Plants(b), 'plants'
            ok(np.array_equal(A.id, B.id), name, 'has other plants')
        if kind and len(A.xyz) == len(B.xyz):
            ok(np.isfinite(B.xyz).all(), name, 'holds no numbers')
            if np.abs(A.xyz[:, [0, 2]]-B.xyz[:, [0, 2]]).max(initial=0) > 1e-3:
                note.append(name+' has corners moved in plan')
            d = np.abs(A.xyz[:, 1]-B.xyz[:, 1])            # breaks.py sinks by 6 m what is to go, and old ground below what it lays
            most[kind] = max(most.get(kind, 0), float(d[d < 3].max(initial=0))); sunk += int((d >= 3).sum())
    changed = {n for sub, n, _ in files if sub == 'public'}
    # ground cells: sizes, and the checksums of those that the beaches cut
    faces = new.json('shore/ground/faces.json')
    sizes = {c['path']: c for c in cells(new)}
    index = new.json('ground/cells/index.json')
    for p, c in sizes.items():
        i, j, k, l = c['at']
        if p in changed:
            ok(new.file(p).stat().st_size == index[i][j][k][l], p, 'has another size in the list')
        if c['name'] in faces:
            ok(faces[c['name']]['crc'] == zlib.crc32(new.raw(p)), p, 'has another checksum than the beaches know')
    # objects: sizes, heights, tables with corner counts
    rows, parts, high = new.json('props/index.json'), new.json('props/cells/index.json'), new.json('props/cells/heights.json')
    ok(len(high) == sum(f['tier'] < 2 for f in listed.values()), 'props/cells/heights.json has another length than the list')
    ok([p for p in listed if p in old_tiles] == [p for p in old_tiles if p in listed], 'the object files are in another order')
    paving, thin = new.json('props/paving.bin', {}), new.json('props/thinned.bin', {'tiles': {}})
    corners = {}
    for p, f in listed.items():
        if p not in changed:
            continue
        r = rows[f['row']][8] if f['part'] is None else parts[f['key']][f['part']][4]
        ok(new.file(p).stat().st_size == r, p, 'has another size in the list')
        t = codec.Tile(new.raw(p)); corners[f['id']] = t.n
        ok(f['span'] < 0 or abs(high[f['span']]-np.ptp(t.xyz[:, 1])) < 1.01, p, 'has another height in the list')
        b = f['box']
        ok(t.xyz[:, 0].min() > b[0]-1.01 and t.xyz[:, 2].min() > b[1]-1.01 and t.xyz[:, 0].max() < b[2]+1.01 and t.xyz[:, 2].max() < b[3]+1.01, p, 'reaches out of its box')
        ok(f['id'] in thin['tiles'], p, 'has no row in thinned.bin, visitors could keep the old file')
    for id, r in paving.items():
        ok(id not in corners or corners[id] == r[0], id, 'has other corners than paving.bin says')
    # small things
    if 'props/small/places.bin' in changed:
        a, b = (s.raw('props/small/places.bin') for s in (site, new))
        ok(len(a) == len(b), 'props/small/places.bin has another length')
    # the beaches
    shore = new.json('shore/index.json')['files']
    for name, (size, word) in shore.items():
        if 'shore/'+name in changed:
            r = new.file('shore/'+name).read_bytes()
            ok(len(r) == size and hashlib.sha1(r).hexdigest()[:8] == word, 'shore/'+name, 'is not as shore/index.json says')
    ok(all('shore/'+n == 'shore/index.json' or n in shore for n in (q[6:] for q in changed if q.startswith('shore/'))), 'a file of the shore is in no list')
    pits = out/'src/step-pits.json'
    ids = {f['id'] for f in listed.values()}
    if pits.is_file():
        ok(set(json.loads(pits.read_text())) <= ids, 'step-pits.json names files that do not exist')
    print(len(files), 'files,', round(sum(p.stat().st_size for *_, p in files)/1e6, 1), 'MB;', ', '.join(f'{k} {v}' for k, v in sorted(count.items())))
    print('largest change of height, m:', {k: round(v, 2) for k, v in most.items()}, ' new files:', len(more), ' files with other faces or plan:', len(note), ' corners sunk out of sight:', sunk)
    grow = sum(p.stat().st_size-(q.stat().st_size if (q := of_site(site, s, n)) else 0) for s, n, p in files)
    print('the site grows by', round(grow/1e6, 2), 'MB')
    print('\n'.join(['SOUND'] if not bad else [f'{len(bad)} FAULTS']+bad[:40]))
    return not bad


if __name__ == '__main__':
    do, *a = sys.argv[1:] or ['']
    if do == 'key':
        key(Site(a[0]), a[1:])
    elif do == 'join':
        join(Path(a[0]), Site(a[1]), a[2:])
    elif do == 'check':
        sys.exit(not check(Path(a[0]), Site(a[1])))
    else:
        sys.exit(__doc__)
