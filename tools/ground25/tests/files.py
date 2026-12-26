"""Every changed file of a run, byte by byte against the present state: only heights
and normals may differ. Also sizes and checksums in the lists.                             python files.py <run folder>

Knows the formats from their description, not from the tool's code."""
import collections
import hashlib
import re
import zlib
from concurrent.futures import ProcessPoolExecutor

from lib import *


def spans(n, *parts):
    return [(a*n, b*n) for a, b in parts]


def apart(a, b, free):
    """True if bytes outside the free spans differ"""
    if len(a) != len(b):
        return True
    x, y = np.frombuffer(a, 'u1'), np.frombuffer(b, 'u1')
    d = x != y
    for s, e in free:
        d[s:e] = False
    return bool(d.any())


def leaves(a, b, path=()):
    if type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        yield path, 'type'
    elif isinstance(a, dict):
        if list(a) != list(b):
            yield path, 'keys'
        else:
            for k in a:
                yield from leaves(a[k], b[k], path+(k,))
    elif isinstance(a, list):
        if len(a) != len(b):
            yield path, 'length'
        else:
            for i, (p, q) in enumerate(zip(a, b)):
                yield from leaves(p, q, path+(i,))
    elif a != b:
        yield path, (a, b)


def extra(S_, name, key=None):
    """Rows that a run adds at the end of a list"""
    a, b = (q.json(name)[key] if key else q.json(name) for q in (Site(), S_))
    return b[len(a):] if name in S_.changed else []


def one(job):
    name, run = job
    r = dict(name=name, bad=[], corners=0, moved=0, most=0., family=name.split('/')[0])
    bad = r['bad'].append
    if not (Path(SET['present'])/name).is_file():
        # Steps and walls that are built are files of their own, listed at the end of the index; so are new beds
        k, S_ = name.split('/')[-1][:-4], Site(run)
        if name.count('/') == 1 and name.startswith('props/') and any('%d_%d_%d' % tuple(q[:3]) == k for q in extra(S_, 'props/index.json')):
            p, _, _, f = prop(S_.raw(name))
            r.update(built=len(f))
            if not np.isfinite(p).all() or f.max(initial=0) >= len(p):
                bad('new object with broken corners')
        elif name.startswith('beds/') and any(q[0] == k for q in extra(S_, 'beds/index.json', 'cells')):
            r.update(built=0)
        elif name == 'ground/cells/laid.bin':
            # Lawn and earth laid into the ground beside new steps and walls: blocks of 12 bytes, rows of five numbers, pieces of nine
            raw, at, n = S_.raw(name), 0, 0
            while at+12 <= len(raw):
                rows, count = struct.unpack_from('<II', raw, at+4)
                p = np.frombuffer(raw, '<f4', 9*count, at+12+20*rows) if at+12+20*rows+36*count <= len(raw) else np.array([np.nan])
                if not np.isfinite(p).all() or (np.frombuffer(raw, '<u4', 5*rows, at+12)[4::5] & 0xffffff).sum() != count:
                    bad('laid ground with broken pieces')
                    break
                at, n = at+12+20*rows+36*count, n+count
            if at != len(raw):
                bad('laid ground of another length than its blocks say')
            r.update(built=n)
        else:
            bad('new file that no list names')
        return r
    pa, pb = Path(SET['present'])/name, Path(run)/'public'/name
    da, db = pa.read_bytes(), pb.read_bytes()
    a, b = unpack(da), unpack(db)
    r['bytes'] = [len(da), len(db)]
    if (da[:2] == b'\x1f\x8b') != (db[:2] == b'\x1f\x8b'):
        bad('packed in one state only')
    if a == b:
        r['same'] = True
        return r
    top = name.split('/')[0]
    if name.startswith(('props/', 'buildings/')) and name.endswith('.bin'):
        if top == 'buildings':
            bad('a building changed')
        n = struct.unpack_from('<I', a)[0]
        if apart(a, b, [(8+4*n, 8+8*n), (8+16*n, 8+19*n)]):
            bad('more than heights and normals differ')
        else:
            d = column(b, 1)-column(a, 1)
            r.update(corners=n, moved=int((d != 0).sum()), most=float(np.abs(d).max()))
    elif '/cells/SEC_' in name or name.startswith('ground/cells/') and re.search(r'/[A-Z]+_\d', name):
        n = struct.unpack_from('<I', a)[0]
        if apart(a, b, [(16+4*n, 16+8*n), (16+12*n, 16+15*n)]):
            bad('more than heights and normals differ')
        else:
            f = lambda q: np.bitwise_xor.accumulate(words(q, 16+4*n, n)).view('f4')
            d = f(b)-f(a)
            r.update(corners=n, moved=int((d != 0).sum()), most=float(np.abs(d).max()))
            if not np.isfinite(d).all():
                bad('heights that are no numbers')
    elif name.startswith('trees/cells/') and name.endswith('.bin') and '/model' not in name and len(a) % 35 == 0:
        n = len(a)//35
        if apart(a, b, spans(n, (9, 13))):
            bad('more than heights differ')
        else:
            f = lambda q: np.stack([np.frombuffer(q, 'u1', n, (9+i)*n) for i in range(4)], 1).copy().view('<f4').ravel()
            d = f(b)-f(a)
            r.update(corners=n, moved=int((d != 0).sum()), most=float(np.abs(d).max()))
    elif name.startswith('beds/') and name.endswith('.bin'):
        p, q = (np.frombuffer(v, '<u2') for v in (a, b))
        if len(p) != len(q) or len(p) % 8 or (np.delete(p.reshape(-1, 8), 2, 1) != np.delete(q.reshape(-1, 8), 2, 1)).any():
            bad('more than heights differ')
        else:
            d = (q[2::8].astype(float)-p[2::8])/512
            r.update(corners=len(d), moved=int((d != 0).sum()), most=float(np.abs(d).max()))
    elif name in ('ground/cells/base.bin', 'shore/ground/base.bin'):
        s = (a[2]*32+1)*(a[3]*32+1)
        if apart(a, b, [(4, 4+4*s)]):
            bad('more than heights differ')
    elif name == 'ground/covered.bin':
        n = struct.unpack_from('<I', a)[0]
        if len(a) != len(b) or a[:4] != b[:4]:
            bad('another number of blocks')
        else:
            p, q = (np.frombuffer(v, '<f4', 3*n, 4).reshape(-1, 3) for v in (a, b))
            c, e = (np.frombuffer(v, 'u1', 1024*n, 4+12*n) for v in (a, b))
            if (p[:, :2] != q[:, :2]).any():
                bad('blocks at other places')
            r['floors'] = [int((c > 0).sum()), int((e > 0).sum())]
            r['floors_lost'], r['floors_won'] = int(((c > 0) & (e == 0)).sum()), int(((c == 0) & (e > 0)).sum())
            if r['floors_lost']+r['floors_won'] > .001*(c > 0).sum():
                bad(f"floors under roofs: {r['floors_lost']} cells lost, {r['floors_won']} new")
    elif name == 'ground/barriers.bin':
        (n, t), (m, u) = (struct.unpack_from('<II', v) for v in (a, b))
        r['entries'] = [t, u]
        if n != m or a[8:8+4*n] != b[8:8+4*n]:
            bad('blocks at other places')
        elif abs(t-u) > .001*t:
            bad(f'{t} barrier cells before, {u} after')
        elif t == u and (a[8+6*n:8+8*n] != b[8+6*n:8+8*n] or ((np.frombuffer(a, 'u1', t, 8+8*n)^np.frombuffer(b, 'u1', t, 8+8*n)) & 127).any()):
            bad('barrier cells at other places')
    elif name.endswith('.json'):
        A_, B_ = json.loads(a), json.loads(b)
        if name in ('props/index.json', 'props/cells/heights.json'):
            r['added'] = len(B_)-len(A_)
            B_ = B_[:len(A_)]
        elif name == 'beds/index.json':
            r['added'] = len(B_['cells'])-len(A_['cells'])
            B_['cells'] = B_['cells'][:len(A_['cells'])]
        c = collections.Counter()
        for p, v in leaves(A_, B_):
            q = '/'.join('#' if isinstance(k, int) else '*' for k in p)
            c[q] += 1
            if v in ('type', 'keys', 'length') or not isinstance(v[0], (int, float)) and name != 'shore/index.json':
                bad(f"{'/'.join(map(str, p))}: {v}")
        r['numbers'] = dict(c)
        if name == 'shore/ground/faces.json' and any(p[-1] != 'crc' for p, _ in leaves(A_, B_)):
            bad('more than checksums differ')
        ok = ('finishes/street-lamps.json', 'trees/mall.json', 'ground/cells/index.json', 'props/index.json', 'props/cells/index.json', 'props/cells/heights.json',
              'shore/index.json', 'shore/ground/faces.json', 'outer/index.json')
        if name not in ok and not (name == 'beds/index.json' and all(p[0] == 'models' and p[-1] == 'count' and v[1] >= v[0] for p, v in leaves(A_, B_))):
            bad('a list that should not change')
        # In rows with a place only the height may change
        if name == 'finishes/street-lamps.json' and any(p[-1] != 1 for p, _ in leaves(A_, B_)):
            bad('a lamp moved in plan or changed its light')
        if name == 'props/index.json' and any(p[-1] != 8 for p, _ in leaves(A_, B_)) or name == 'props/cells/index.json' and any(p[-1] != 4 for p, _ in leaves(A_, B_)):
            bad('more than the sizes of files differs')
    else:
        bad('a kind of file that should not change')
    return r


def source(run):
    """Changed sources: only numbers may differ"""
    out, folder = [], Path(run)/'src'
    for p in sorted(folder.rglob('*')) if folder.is_dir() else []:
        if not p.is_file():
            continue
        n = p.relative_to(folder).as_posix()
        old = CODE/'src'/n
        if not old.is_file():
            out.append(dict(name='src/'+n, bad=['new file']))
            continue
        num = r'(?<![\w.])-?\d*\.?\d+(?:e-?\d+)?'
        a, b = (q.read_text(encoding='utf8').replace('\r\n', '\n') for q in (old, p))
        if a == b:
            continue
        x, y = re.split(num, a), re.split(num, b)
        i, j = re.findall(num, a), re.findall(num, b)
        d = [(u, v) for u, v in zip(i, j) if u != v]
        out.append(dict(name='src/'+n, bad=[] if x == y else ['more than numbers differs'], numbers=d[:20], count=len(d)))
    return out


def sizes(run):
    """Sizes and checksums in the lists against the files they speak of"""
    bad, S_ = [], Site(run)
    disk = lambda n: S_.path(n).stat().st_size
    base = Site()
    old = lambda n: (Path(SET['present'])/n).stat().st_size
    look = 0
    # A list is only held to its number where it was right in the present state (the published files are packed again after it)
    a, b = base.json('props/index.json'), S_.json('props/index.json')
    ca, cb = base.json('props/cells/index.json'), S_.json('props/cells/index.json')
    n = len(extra(S_, 'props/index.json'))
    if n:
        look += n
        if len(extra(S_, 'props/cells/heights.json')) != n:
            bad.append(f"props/index.json has {n} new rows, props/cells/heights.json {len(extra(S_, 'props/cells/heights.json'))}")
        for q in b[-n:]:
            f = 'props/%d_%d_%d.bin' % tuple(q[:3])
            if f not in S_.changed or q[8] != disk(f):
                bad.append(f'{f}: listed, but missing or of another size')
    for p, q in zip(a, b):
        k = '%d_%d_%d' % tuple(p[:3])
        todo = [(f'props/cells/{k}_{i}.bin', u[4], v[4]) for i, (u, v) in enumerate(zip(ca[k], cb[k]))] if k in ca else [(f'props/{k}.bin', p[8], q[8])]
        for n, u, v in todo:
            if n in S_.changed:
                look += 1
                if u == old(n) and v != disk(n):
                    bad.append(f'{n}: the list says {v} bytes, the file has {disk(n)}')
    for n in ('shore/index.json', 'outer/index.json'):
        for k, (size, code) in (S_.json(n).get('files') or {}).items():
            f = n[:6]+k
            if n in S_.changed or f in S_.changed:
                look += 1
                if hashlib.sha1(S_.path(f).read_bytes()).hexdigest()[:8] != code or disk(f) != size:
                    bad.append(f'{f}: size or checksum in {n} is wrong')
    # The shore names the checksum of every cell it takes faces from
    n = 'shore/ground/faces.json'
    for k, v in S_.json(n).items():
        f = f'ground/cells/{k}.bin'
        if n in S_.changed or f in S_.changed:
            look += 1
            if zlib.crc32(S_.raw(f)) != v['crc'] and zlib.crc32(base.raw(f)) == base.json(n)[k]['crc']:
                bad.append(f'{f}: {n} has the checksum of another state')
    return dict(looked=look, bad=bad)


def check(run):
    S_ = Site(run)
    with ProcessPoolExecutor(JOBS) as ex:
        R = list(ex.map(one, [(n, str(run)) for n in sorted(S_.changed)], chunksize=16))
    out = dict(files=len(R), same=sum(bool(r.get('same')) for r in R), built={r['name']: r['built'] for r in R if 'built' in r}, by_folder=dict(collections.Counter('/'.join(r['name'].split('/')[:-1]) for r in R)),
               corners=sum(r['corners'] for r in R), moved=sum(r['moved'] for r in R), most_m=round(max([r['most'] for r in R], default=0), 3),
               bytes=[sum(r.get('bytes', (0, 0))[i] for r in R) for i in (0, 1)],
               bad=[f"{r['name']}: {b}" for r in R for b in r['bad']], sources=source(run), lists=sizes(run))
    out['notes'] = {r['name']: {k: r[k] for k in ('floors', 'floors_lost', 'floors_won', 'entries', 'numbers', 'added') if k in r} for r in R if r['name'].endswith(('covered.bin', 'barriers.bin', '.json'))}
    out['bad'] += [f"{r['name']}: {b}" for r in out['sources'] for b in r['bad']]+out['lists']['bad']
    out['outer'] = sorted(n for n in S_.changed if n.startswith(('outer/', 'shore/')))
    out['bad'] += [f'{n}: only shore/ground/base.bin and the lists with checksums may change here' for n in out['outer'] if n not in ('shore/ground/base.bin', 'shore/ground/faces.json', 'shore/index.json', 'outer/index.json')]
    return out


if __name__ == '__main__':
    r = check(sys.argv[1])
    print(json.dumps(r, indent=1)[:6000])
