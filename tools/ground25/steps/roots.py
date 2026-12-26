"""Shrubs, herbs, trees and the plants of the garden beds on ground that flights and walls have moved go along with it.
    python steps/roots.py <OUT>           (area.py finish does it)
OUT/steps/roots.json: how many of each, and every tree with its move."""
from lib import *
sys.path.insert(1, str(HERE.parent))
import codec

ON, LEAST, MOST = .35, .04, 4.                 # m: counts as standing on the ground; smallest and largest move


def follow(out):
    from common import lists
    work, built, site = out/'steps', out/'built', out/'site'
    X = np.fromfile(work/'xyz.f32', '<f4').reshape(-1, 3).astype('f8')
    Y, I = np.fromfile(work/'y.f32', '<f4').astype('f8'), np.fromfile(work/'index.u32', '<u4').reshape(-1, 3)
    was, now = X[I], X[I].copy()
    now[..., 1] = Y[I]
    new = []
    for t in json.loads((work/'new.json').read_text())['tiles']:
        q = codec.Tile(codec.load('props/'+'_'.join(map(str, t['key']))+'.bin', built).raw)
        i = q.index
        c = q.xyz[i].astype('f8')
        n = np.cross(c[:, 1]-c[:, 0], c[:, 2]-c[:, 0])
        new.append(c[np.isin(q.rgba[i[:, 0], 3] & 15, (0, 1, 2, 3, 4, 5, 6, 11)) & (np.abs(n[:, 1]) > .5*np.linalg.norm(n, axis=1))])
    if (work/'laid.f32').exists():                 # lawn and earth laid into the ground itself
        new.append(np.fromfile(work/'laid.f32', '<f4').reshape(-1, 3, 3).astype('f8'))
    new = np.concatenate(new) if new else np.zeros((0, 3, 3))
    moved = np.concatenate([was[(np.abs(was[..., 1]-now[..., 1]) > .01).any(1)], new])
    if not len(moved):
        return {}
    spots = {(int(a), int(b)) for a, b in np.unique(np.floor(np.concatenate([moved[:, k][:, [0, 2]] for k in range(3)]+[moved[..., [0, 2]].mean(1)])/8), axis=0)}
    spots = {(a+i, b+j) for a, b in spots for i in (-1, 0, 1) for j in (-1, 0, 1)}
    G0, G1 = Mesh(was), Mesh(np.concatenate([now, new]))
    b = [moved[..., 0].min()-8, moved[..., 2].min()-8, moved[..., 0].max()+8, moved[..., 2].max()+8]
    count, off = {}, []
    every = lists((b[0], b[1], b[2], b[3]))
    for kind in ('plants', 'beds'):
        for f in every[kind]:
            src = built if (built/f['path']).exists() else site
            if not (src/f['path']).exists():
                continue
            file = codec.load(f['path'], src)
            tree = 'trunks' in f['path']
            t = codec.Beds(file.raw, f['x0'], f['z0']) if kind == 'beds' else codec.Plants(file.raw)
            p = np.asarray(t.xyz, 'f8')
            i = np.flatnonzero((p[:, 0] > b[0]) & (p[:, 0] < b[2]) & (p[:, 2] > b[1]) & (p[:, 2] < b[3]))
            i = i[[(int(u), int(v)) in spots for u, v in np.floor(p[i][:, [0, 2]]/8)]] if len(i) else i
            if not len(i):
                continue
            y0 = G0.hit(p[i, 0], p[i, 2], p[i, 1]+ON)[1]
            y1 = G1.hit(p[i, 0], p[i, 2], np.maximum(p[i, 1], y0)+MOST/2)[1]
            d = y1-y0
            # what stands on the ground, and not what the builders have put away or set themselves
            k = np.isfinite(d) & (np.abs(p[i, 1]-y0) < ON) & (np.abs(d) > LEAST) & (np.abs(d) < MOST) & (np.abs(p[i, 1]-y1) > LEAST)
            if not k.any():
                continue
            if tree:                               # roots reach some way down
                k &= (d < -.1) | (d > .3)
                off += [[round(float(v), 2) for v in (*p[j], e)] for j, e in zip(i[k], d[k])]
            dy = np.zeros(len(p))
            dy[i[k]] = d[k]
            to = built/f['path']
            to.parent.mkdir(parents=True, exist_ok=True)
            raw = t.raised(dy)
            to.unlink(missing_ok=True)
            codec.store(file, raw, to)
            what = 'beds' if kind == 'beds' else 'trees' if tree else f['path'].split('/')[-1].split('-')[0]
            count[what] = count.get(what, 0)+int(k.sum())
    (work/'roots.json').write_text(json.dumps(dict(moved=count, trees=off)))
    print('plants that went along with the ground:', count, flush=True)
    return count


if __name__ == '__main__':
    follow(Path(sys.argv[1]))
