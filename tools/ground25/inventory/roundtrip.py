"""Proof that a run changes heights and nothing else, for every file that can be written again.

For each file, with the classes the tool itself uses (codec.py):
    zero    a change of 0 gives the bytes before gzip back, and store() the file itself
    raised  after a change that differs from corner to corner (-0.3 .. +0.3 m) all bytes outside the y plane are the
            same, and the heights read again are the wished ones to half a step
    index   the sizes in the index files are those of the files
and with the site's own decoders (roundtrip.mjs) that the raised files read back the same way.
-> roundtrip.json      python roundtrip.py [kind ...]"""
import collections
import tempfile
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace
from lib import *
import codec

KINDS = ['ground', 'props', 'buildings', 'horizon', 'plants', 'beds', 'rooms', 'shared']


def read(path):
    b = (SITE/path[3:] if path.startswith('../src') else SITE/'public'/path).read_bytes()
    z = b[:2] == b'\x1f\x8b'
    return SimpleNamespace(path=path, bytes=b, zipped=z, raw=gzip.decompress(b) if z else b, file=None)


def wave(n, seed):
    return np.random.default_rng(seed).uniform(-.3, .3, n)


def outside(a, b, spans):
    """All bytes outside the spans are the same"""
    if len(a) != len(b):
        return False
    a, b = np.frombuffer(a, 'u1'), np.frombuffer(b, 'u1')
    d = np.flatnonzero(a != b)
    ok = np.zeros(len(d), bool)
    for s, e in spans:
        ok |= (d >= s) & (d < e)
    return bool(ok.all())


def stored(f, raw):
    """What store() would write for this payload: the file itself when nothing changed"""
    with tempfile.TemporaryDirectory(dir=TMP) as t:
        p = Path(t)/'x'
        codec.store(f, raw, p)
        return p.read_bytes()


def one(job):
    kind, f = job
    file = read(f['path'])
    r = file.raw
    out = dict(kind=kind if kind != 'props' else 'props tier %d' % f['tier'], path=f['path'], bytes=len(file.bytes), n=0)
    seed = len(r)
    if kind in ('ground', 'props', 'buildings'):
        t = (codec.Cell if kind == 'ground' else codec.Tile)(r)
        n = out['n'] = t.n
        span = (16+4*n, 16+8*n) if kind == 'ground' else (8+4*n, 8+8*n)
        zero = t.raised(np.zeros(n))
        dy = wave(n, seed)
        up = t.raised(dy)
        u = type(t)(up)
        step = 1e-5 if kind == 'ground' else 1/16384+1e-9
        ok = outside(r, up, [span]) and np.abs(u.xyz[:, 1].astype('f8')-t.xyz[:, 1]-dy).max(initial=0) <= step and np.array_equal(u.xyz[:, [0, 2]], t.xyz[:, [0, 2]])
        if n:
            out['reach'] = int(t.index.max()) < n
    elif kind == 'horizon':
        end, zero, ok = 0, bytearray(), True
        for q in sorted(f['all'], key=lambda q: q['start']):
            assert q['start'] == end
            end = q['end']
            t = codec.Tile(r[q['start']:end])
            zero += t.raised(np.zeros(t.n))
            dy = wave(t.n, seed)
            up = t.raised(dy)
            ok &= outside(t.raw, up, [(8+4*t.n, 8+8*t.n)]) and np.abs(codec.Tile(up).xyz[:, 1]-t.xyz[:, 1]-dy).max(initial=0) <= 1/16384+1e-9
            out['n'] += t.n
        zero = bytes(zero)
        assert end == len(r)
    elif kind == 'plants':
        t = codec.Plants(r)
        n = out['n'] = t.n
        zero, dy = t.raised(np.zeros(n)), wave(n, seed)
        up = t.raised(dy)
        ok = outside(r, up, [(9*n, 13*n)]) and np.abs(codec.Plants(up).xyz[:, 1].astype('f8')-t.xyz[:, 1]-dy).max(initial=0) < 1e-5
    elif kind == 'beds':
        t = codec.Beds(r, f['x0'], f['z0'])
        n = out['n'] = len(t.rows)
        zero, dy = t.raised(np.zeros(n)), wave(n, seed)
        up = codec.Beds(t.raised(dy), f['x0'], f['z0'])
        ok = np.array_equal(np.delete(up.rows, 2, 1), np.delete(t.rows, 2, 1)) and np.abs(up.xyz[:, 1]-t.xyz[:, 1]-dy).max(initial=0) <= 1/1024+1e-9
        up = up.raw
    elif f['path'].endswith('base.bin'):
        t = codec.StandIn(r)
        out['n'] = t.corners.size
        zero = t.changed(t.corners, t.centres)
        rng = np.random.default_rng(seed)
        a, b = rng.integers(-60, 61, t.corners.shape), rng.integers(-60, 61, t.corners.shape)
        up = t.changed(t.corners+a, t.centres+b)
        u, m = codec.StandIn(up), 4+4*t.corners.size
        ok = np.array_equal(u.corners, t.corners+a) and np.array_equal(u.centres, t.centres+b) and up[:4] == r[:4] and up[m:] == r[m:]
    else:
        return out | dict(zero=None)                              # in roundtrip.mjs
    out['zero'] = zero == r
    out['raised'] = bool(ok)
    out['file'] = stored(f=file, raw=zero) == file.bytes
    if kind == 'props' and f['tier'] == 0 or kind in ('ground', 'plants') and seed % 7 == 0:
        # A sample for the site's own decoder
        d = TMP/'raised'
        d.mkdir(exist_ok=True)
        (d/(kind+'~'+f['path'].replace('/', '~'))).write_bytes(up)
    return out


def sizes():
    """The byte columns of the index files against the files. Returns number and list of differences"""
    f = lists()
    count, bad = collections.Counter(), []
    for kind in ('ground', 'props', 'buildings'):
        cache = {}
        for x in f[kind]:
            index = x.get('index', {'ground': 'ground/cells/index.json', 'buildings': 'buildings/index.json'}.get(kind))
            v = cache.setdefault(index, jsite(index))
            try:
                for k in x['at']:
                    v = v[k]
            except (KeyError, IndexError, TypeError):
                v = None
            size = (SITE/'public'/x['path']).stat().st_size
            count[kind, 'same' if v == size else 'list' if isinstance(v, list) else 'other'] += 1
            if v != size and len(bad) < 20:
                bad.append([x['path'], size, v if not isinstance(v, list) else v[:4]])
    return {f'{a} {b}': n for (a, b), n in count.items()}, bad


if __name__ == '__main__':
    t0 = time.time()
    f = lists()
    want = sys.argv[1:] or KINDS
    jobs = [(k, {'path': x} if isinstance(x, str) else x) for k in want for x in f[k]]
    here = lambda j: SITE/j[1]['path'][3:] if j[1]['path'].startswith('../src') else SITE/'public'/j[1]['path']
    print('light of the walls, no heights, not copied:', [j[1]['path'] for j in jobs if not here(j).exists()])
    jobs = [j for j in jobs if here(j).exists()]
    jobs.sort(key=lambda j: -here(j).stat().st_size)
    with ProcessPoolExecutor(JOBS) as pool:
        R = list(pool.map(one, jobs, chunksize=4))
    T, bad = collections.OrderedDict(), []
    for r in sorted(R, key=lambda r: r['kind']):
        k = r['kind'] if r['kind'] != 'shared' else r['path']
        t = T.setdefault(k, dict(files=0, bytes=0, corners=0, zero=0, raised=0, file=0, elsewhere=0))
        t['files'] += 1; t['bytes'] += r['bytes']; t['corners'] += r['n']
        if r['zero'] is None:
            t['elsewhere'] += 1
        else:
            for c in ('zero', 'raised', 'file'):
                t[c] += r[c]
            if not (r['zero'] and r['raised'] and r['file'] and r.get('reach', True)):
                bad.append(r)
    for k, t in T.items():
        print('%-28s' % k, t)
    print('failed', len(bad), bad[:5])
    s, b = sizes()
    print('byte columns', s, b[:6])
    (OUT/'roundtrip.json').write_text(json.dumps(dict(python=T, failed=bad, columns=s, columns_other=b), indent=1))
    print(round(time.time()-t0), 's')
