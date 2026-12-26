"""Does the bench find faults? Makes a run with planted faults and looks whether each
limit reports its own, and a run without any change, which must pass.
    python selftest.py        (some minutes; box of 80 x 80 m under the name selftest)"""
import shutil
import time

import bench
from lib import *

NAME, BOX = 'selftest', [-130., 60., -50., 140.]


def cell_with(raw, dy):
    """A ground cell with other heights: dy(x, y, z) in metres"""
    n = struct.unpack_from('<I', raw)[0]
    x, y, z = (np.bitwise_xor.accumulate(words(raw, 16+4*n*k, n)).view('f4') for k in range(3))
    bits = (y+dy(x, y, z)).astype('f4').view('u4')
    d = bits.copy()
    d[1:] ^= bits[:-1]
    return raw[:16+4*n]+d.astype('<u4').view('u1').reshape(n, 4).T.tobytes()+raw[16+8*n:]


def prop_with(raw, axis, move):
    """A file of objects with one axis moved: move(corners) in metres"""
    n = struct.unpack_from('<I', raw)[0]
    p = prop(raw)[0]
    v = p[:, axis]+np.round(move(p)*8192)/8192
    q = np.round(v*8192).astype('i8')-(v < 0)
    d = np.diff(q, prepend=0).astype('i4')
    w = ((d << 1) ^ (d >> 31)).astype('<i4').view('u1').reshape(n, 4).T.tobytes()
    return raw[:8+4*n*axis]+w+raw[8+4*n*(axis+1):]


def put(run, name, raw):
    f = run/'public'/name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(gzip.compress(raw, 1) if (PRESENT/name).read_bytes()[:2] == b'\x1f\x8b' else raw)


def main():
    f = TESTS/'areas.json'
    extra = json.loads(f.read_text()) if f.is_file() else {}
    extra[NAME] = BOX
    f.write_text(json.dumps(extra))
    AREAS[NAME] = BOX
    S, run, t = Site(), TESTS/'w'/'planted', time.time()
    shutil.rmtree(run, ignore_errors=True)
    planted = []
    # 1  one ground cell inside the box stands 0.6 m higher: gaps, stops, buried paving, doors, things that float or sink
    cells = [(f'ground/cells/{s}.{i}.bin', b) for s, L in S.json('ground/cells/index.json') for i, b in enumerate(L)]
    inside = lambda b: max(0, min(b[2], BOX[2])-max(b[0], BOX[0]))*max(0, min(b[3], BOX[3])-max(b[1], BOX[1]))
    name, b = max(cells, key=lambda c: inside(c[1])/((c[1][2]-c[1][0])*(c[1][3]-c[1][1])))
    put(run, name, cell_with(S.raw(name), lambda x, y, z: np.full(len(x), .6)))
    planted.append(f'{name} {b[:4]} higher by 0.6 m')
    # 2  a file of objects moves 5 cm in plan
    k = next(q[0] for q in props_files() if q[0].startswith('props/cells') and meets(q, BOX))
    put(run, k, prop_with(S.raw(k), 0, lambda p: np.full(len(p), .05)))
    planted.append(f'{k} 5 cm east')
    # 3  a building moves
    k = next(q[0] for q in shell_files() if meets(q, BOX))
    put(run, k, prop_with(S.raw(k), 1, lambda p: np.full(len(p), .01)))
    planted.append(f'{k} 1 cm up')
    print('\n'.join(planted))
    got = {}
    for run_, name in ((run, 'planted'), (TESTS/'w'/'same', 'same')):
        (run_/'public').mkdir(parents=True, exist_ok=True)
        if name == 'planted':
            import files
            r = dict(files=files.check(run_))
            got['files'] = r['files']['bad']
            # The files checks have it; the shown ground refuses files that differ in plan, so take them out for the others
            for n in list(Site(run_).changed):
                if not n.startswith('ground/'):
                    (run_/'public'/n).unlink()
        import flood
        import heights
        import walks
        w = TESTS/'w'/'self'
        w.mkdir(exist_ok=True)
        r = dict(heights=heights.check(NAME, run_, w), flood=flood.check(NAME, run_, w), walks=walks.check(NAME, run_, w), seconds={})
        got[name] = {n: len(v) for n, v in bench.limits(r) if v is not None}
    print(json.dumps(got, indent=1))
    # A corner of the outer rim that moves, and a file that no layer has
    p = np.load(TESTS/'present'/'rim.npy')[1000].tolist()
    b = [p[0]-12, p[2]-12, p[0]+12, p[2]+12]
    g = Ground(b)
    g.b = g.a.copy()
    m = (g.a == np.array(p, 'f4')).all(2)
    g.b[m] += np.array([0, .05, 0], 'f4')
    q = heights.rim(g, b)
    try:
        Site(TESTS/'w'/'same').raw('ground/cells/none.bin')
        missing = False
    except FileNotFoundError:
        missing = True
    print('rim corner found:', q['moved'] == 1, q['worst'], ' missing file is an error:', missing)
    # A new file with objects: right if the lists name it with its size, wrong if they do not
    import files
    new, row = TESTS/'w'/'built', next(r for r in S.json('props/index.json') if (PRESENT/('props/%d_%d_%d.bin' % tuple(r[:3]))).is_file())
    shutil.rmtree(new, ignore_errors=True)
    raw = gzip.compress(S.raw('props/%d_%d_%d.bin' % tuple(row[:3])), 6)
    built = []
    for listed in (True, False):
        for name, add in (('props/index.json', [row[0], 990, 0, *row[3:8], len(raw)]), ('props/cells/heights.json', [1, 0])):
            (new/'public'/name).parent.mkdir(parents=True, exist_ok=True)
            (new/'public'/name).write_text(json.dumps(S.json(name)+[add]*listed))
        (new/'public'/'props'/f'{row[0]}_990_0.bin').write_bytes(raw)
        r = files.check(new)
        built.append((len(r['built']), r['bad']))
    print('new object listed:', built[0], ' not listed:', built[1])
    built = built[0] == (1, []) and built[1][0] == 0 and len(built[1][1]) == 1
    want = ['No newly unreachable', 'No new stop on mapped', 'No newly buried', 'corners of the ground', 'things against', 'joints']
    ok = all(any(w in n and c for n, c in got['planted'].items()) for w in want) and not any(got['same'].values()) and len(got['files']) >= 2 and q['moved'] == 1 and missing and built
    print('not found:', [w for w in want if not any(w in n and c for n, c in got['planted'].items())])
    extra.pop(NAME)
    f.write_text(json.dumps(extra))
    print('SELFTEST', 'passed' if ok else 'FAILED', round(time.time()-t), 's')
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()
