"""All light of the outer map in one go: the scene is built once.

    PY=D:/UBC/ubc-web-source/.venv/Scripts/python.exe
    $PY tools/outer/load/light.py --snap <folder with parts/ and occ/> --out <folder> [--samples 96] [--no-refine] [--no-tiles] [--no-props] [--no-lamps] [--no-shade]

1. fine/   the parts again, with two changes. Long edges of walls, roofs and soffits get a corner where the light between
           their ends is not what the page would interpolate (no more wedges of light over large walls). Leaf triangles
           that lie wholly inside another shrub are gone.
2. light.npz    the light of every point that pack.py asks for in fine/
3. props-l.npz  the light of the street things (tools/outer/edges/things.py --points)
4. lamps.bin    the live street lanterns with the shadow each one throws (lamps.py)
5. shade.bin    sky at the ground with the new things divided by sky without them
"""
import argparse, glob, os, shutil, subprocess, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('--snap', required=True); a.add_argument('--out', required=True); a.add_argument('--samples', type=int, default=96); a.add_argument('--fresh', action='store_true')
a.add_argument('--no-refine', action='store_true'); a.add_argument('--no-tiles', action='store_true', help='leave steps 1 and 2 out'); a.add_argument('--no-lamps', action='store_true'); a.add_argument('--no-shade', action='store_true'); a.add_argument('--no-props', action='store_true')
a.add_argument('--grow', type=float, default=.10, help='triangles that may be added to a package, as a share'); a.add_argument('--nolock', action='store_true')
a = a.parse_args(); os.environ['OUTER'] = os.path.abspath(a.snap)
sys.path[:0] = [str(HERE)]
import numpy as np
import trace as tr, outer_codec as oc, pack
from trace import log
SMOOTH = (0, 3, 4, 5, 6, 7, 12, 13, 14)      # kinds that are cut for light; not glass, metal, leaves, lit panes
STEP, LEAST, ROUNDS, RAYS = .9, 1.5, 3, 96


def eye(q):
    """One number for how bright a point looks by day: sky and the bounce, in the weights of the page."""
    return q[:, 0]+.8*q[:, 1:4].mean(1)


def edges_of(o):
    """Long edges of smooth faces: corners i, j, edge number per triangle side, and a corner opposite each."""
    x, t = o['xyz'], o['tri']; ok = np.isin(o['finish'][t[:, 0], 3], SMOOTH)
    f = np.flatnonzero(ok)
    if not len(f): return None
    e = np.stack([t[f][:, [0, 1]], t[f][:, [1, 2]], t[f][:, [2, 0]]], 1).reshape(-1, 2); opp = t[f][:, [2, 0, 1]].reshape(-1); tri = np.repeat(f, 3); side = np.tile([0, 1, 2], len(f))
    length = np.linalg.norm(x[e[:, 0]]-x[e[:, 1]], axis=1); k = length > LEAST
    if not k.any(): return None
    e, opp, tri, side, length = e[k], opp[k], tri[k], side[k], length[k]
    # The same edge of the same face is cut at the same place in both triangles: one number for equal places and directions.
    q = np.round(x*200).astype(np.int64); a, b = q[e[:, 0]], q[e[:, 1]]
    swap = np.array([tuple(u) > tuple(v) for u, v in zip(a, b)]); e2 = np.where(swap[:, None], e[:, ::-1], e); a, b = q[e2[:, 0]], q[e2[:, 1]]
    m = np.round(o['n'][e2[:, 0]]*5).astype(np.int64)
    _, first, num = np.unique(np.concatenate([a, b, m], 1), axis=0, return_index=True, return_inverse=True)
    return dict(e=e2, opp=opp, tri=tri, side=side, length=length, first=first, num=num.reshape(-1))


def refine(s, objects, grow):
    """Splits long edges where the light bends. objects: {ident: near mesh}. Three rounds, the worst first."""
    start = sum(len(o['tri']) for o in objects.values()); room = int(start*grow); known = {}
    for turn in range(ROUNDS):
        P, N, own, plan = [], [], [], []
        for ident, o in objects.items():
            q = edges_of(o)
            if q is None: continue
            x, n = o['xyz'].astype(float), o['n'].astype(float); f = q['first']; i, j = q['e'][f].T; L = q['length'][f]; c = x[q['opp'][f]]
            cross = np.linalg.norm(np.cross(x[j]-x[i], c-x[i]), axis=1)/L        # how wide the triangle beside it is
            keep = np.flatnonzero(cross > .25)
            for k in keep:
                l = L[k]; m = min(12, max(3, int(np.ceil(l/STEP))+1)); u = np.r_[min(.15/l, .1), np.arange(1, m-1)/(m-1), 1-min(.15/l, .1)]
                p = x[i[k]]+(x[j[k]]-x[i[k]])*u[:, None]; way = c[k]-p; p += way*np.minimum(.3, .05/np.maximum(np.linalg.norm(way, axis=1, keepdims=True), 1e-6))
                w = n[i[k]]*(1-u[:, None])+n[j[k]]*u[:, None]; key = (ident, *np.round(x[i[k]]*50).astype(int), *np.round(x[j[k]]*50).astype(int), *np.round(n[i[k]]*5).astype(int))
                if key in known: plan.append((ident, k, u, key, l, cross[k])); continue
                known[key] = None; P.append(p); N.append(w); own.append((key, len(p))); plan.append((ident, k, u, key, l, cross[k]))
        if P:
            v = eye(tr.sample(s, np.concatenate(P), np.concatenate(N), RAYS, lamps=False)); at = 0
            for key, m in own: known[key] = v[at:at+m]; at += m
        score = []
        for r, (ident, k, u, key, l, wide) in enumerate(plan):
            # Points behind a corner board or inside a wall see nothing. They say nothing about the light either.
            v = known[key]; seen = np.flatnonzero(v > .012)
            if len(seen) < 3: continue
            i, j = seen[[0, -1]]; line = np.interp(u, u[[i, j]], v[[i, j]]); v = np.where(v > .012, v, line); d = np.abs(v-line); d[[0, -1]] = 0; m = int(d.argmax())
            # One rough sample must not cut a wall: its neighbours have to lean the same way.
            near = (v-line)[max(1, m-1):m+2]; bend = float(abs(near.mean())); most = float(d[m])
            if most > max(.05, .13*v.mean()) and bend > .45*most: score.append((most*min(l*wide, 30.), r, float(np.clip(u[m], .1, .9))))
        score.sort(reverse=True); cuts = {}; used = 0
        for w, r, u in score:
            if used >= room*(.55 if turn == 0 else 1): break
            ident, k = plan[r][:2]; cuts.setdefault(ident, {})[k] = u; used += 2
        added = 0
        for ident, c in cuts.items(): before = len(objects[ident]['tri']); objects[ident] = split(objects[ident], c); added += len(objects[ident]['tri'])-before
        room -= added; log(f'round {turn+1}: {len(plan)} edges looked at, {len(score)} with a bend, {sum(map(len, cuts.values()))} cut, {added} triangles more')
        if room <= 0 or not cuts: break
    return start


def split(o, cuts):
    """cuts {number of an edge: where}. Triangles with one, two or three cut sides become two, three or four."""
    q = edges_of(o); x, n, f, t = o['xyz'].astype(float), o['n'].astype(float), o['finish'], o['tri']; X, N, F, new = [], [], [], {}; size = len(x)
    def corner(i, j, u):
        nonlocal size
        key = (i, j)
        if key not in new:
            X.append(x[i]+(x[j]-x[i])*u); m = n[i]+(n[j]-n[i])*u; N.append(m/max(np.linalg.norm(m), 1e-9)); g = f[i]+(f[j].astype(float)-f[i])*u; g[3] = f[i, 3]
            if 12 <= g[3] <= 14: low = f[i, :3] & 1; g[:3] = np.clip(np.round((g[:3]-low)/2), 0, 127)*2+low
            F.append(np.round(g).astype('u1')); new[key] = size; size += 1
        return new[key]
    mark = {}
    for r in np.flatnonzero(np.isin(q['num'], list(cuts))):
        i, j = map(int, q['e'][r]); mark.setdefault(int(q['tri'][r]), {})[int(q['side'][r])] = corner(i, j, cuts[int(q['num'][r])])
    X = np.concatenate([x, np.array(X)]) if X else x; keep = np.ones(len(t), bool); T = []
    d = lambda a, b: ((X[a]-X[b])**2).sum()
    for k, m in mark.items():
        keep[k] = False; a, b, c = map(int, t[k]); s = [m.get(0), m.get(1), m.get(2)]          # on ab, bc, ca
        have = [v is not None for v in s]
        if sum(have) == 3: T += [(a, s[0], s[2]), (s[0], b, s[1]), (s[2], s[1], c), (s[0], s[1], s[2])]; continue
        # Turn it so that the first cut side is ab (and, with two, the open one is ca).
        for _ in range(3):
            if have[0] and not have[2]: break
            a, b, c = b, c, a; s = s[1:]+s[:1]; have = have[1:]+have[:1]
        if have[1]:
            T.append((s[0], b, s[1])); T += [(a, s[0], s[1]), (a, s[1], c)] if d(a, s[1]) < d(s[0], c) else [(a, s[0], c), (s[0], s[1], c)]
        else: T += [(a, s[0], c), (s[0], b, c)]
    return dict(xyz=X.astype('f4'), n=np.concatenate([n, np.array(N)]).astype('f4') if N else o['n'], finish=np.concatenate([f, np.array(F)]) if F else f,
                tri=np.concatenate([t[keep], np.array(T, 'i4').reshape(-1, 3)]).astype('i4'))


def hidden(s, objects):
    """Takes leaf triangles away whose corners and middle all lie inside the body of a neighbour."""
    P, N, at = [], [], []
    for ident, o in objects.items():
        t = o['tri']; k = np.flatnonzero(o['finish'][t[:, 0], 3] == oc.KINDS['leaf']) if len(t) else t[:0, 0]
        if len(k): c = o['xyz'][t[k]]; m = o['n'][t[k]]; P.append(np.concatenate([c, c.mean(1, keepdims=True)], 1)); N.append(np.concatenate([m, m.mean(1, keepdims=True)], 1)); at.append((ident, k))
    if not P: return 0
    p, n = np.concatenate(P), np.concatenate(N); n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6); gone = np.zeros(len(p), bool)
    # The middle first, it answers for most.
    b = np.concatenate([tr.buried(s, (p[i:i+200000, 3]+.03*n[i:i+200000, 3]), n[i:i+200000, 3]) for i in range(0, len(p), 200000)]); k = np.flatnonzero(b)
    for c in range(3): k = k[tr.buried(s, p[k, c]+.03*n[k, c], n[k, c])] if len(k) else k
    gone[k] = True; first = 0
    for ident, tri in at:
        g = gone[first:first+len(tri)]; first += len(tri)
        if g.any(): o = objects[ident]; keep = np.ones(len(o['tri']), bool); keep[tri[g]] = False; objects[ident] = pack.used(dict(o, tri=o['tri'][keep]))
    return int(gone.sum())


def light_tiles(s, fine, out, env):
    subprocess.run([sys.executable, str(HERE/'pack.py'), '--parts', str(fine), '--points', str(out/'points.npz')], check=True, stdout=subprocess.DEVNULL, env=env)
    d = np.load(out/'points.npz'); l = tr.encode(tr.sample(s, d['p'], d['n'], a.samples, d['leaf'] > 0)); np.savez(out/'light.npz', light=l)
    g = d['leaf'] > 0; m = lambda k: round(float(np.median(l[k, 0]))/255*.92+.08, 3) if k.any() else None
    log('sky: walls median', m(~g), 'leaves median', m(g), 'clipped night red', float((l[:, 7] == 255).mean()))


def main():
    snap, out = Path(a.snap), Path(a.out); fine = out/'fine'; out.mkdir(parents=True, exist_ok=True); py = sys.executable
    env = {k: v for k, v in os.environ.items() if k != 'OUTER'}      # the other tools find their folders by themselves
    with tr.Heavy(not a.nolock):
        s = tr.scene(fresh=a.fresh)
        if a.no_tiles: pass
        elif a.no_refine: fine = snap/'parts'
        else:
            shutil.rmtree(fine, ignore_errors=True); fine.mkdir(parents=True)
            for name in ('homes', 'village', 'ground', 'edges'):
                if not (snap/'parts'/name).is_dir(): continue
                (fine/name).mkdir()
                for f in (snap/'parts'/name).glob('*.json'): shutil.copy(f, fine/name)
                far, near = {}, {}
                for path in sorted((snap/'parts'/name).glob('*.npz')):
                    if path.name.endswith('.part.npz'): continue
                    try: near[path.stem], far[path.stem] = oc.read_object(path)
                    except Exception as error: print('left out', path, error)
                if name in ('homes', 'village'): start = refine(s, near, a.grow); log(name, start, '->', sum(len(o['tri']) for o in near.values()), 'triangles')
                if name in ('homes', 'edges'): log(name, hidden(s, near), 'leaf triangles inside neighbours are gone,', hidden(s, far), 'far ones')
                for k in near: np.savez(fine/name/(k+'.npz'), **{f'{key}_{c}': o[c] for key, o in (('near', near[k]), ('far', far[k])) for c in ('xyz', 'n', 'finish', 'tri')})
        if not a.no_tiles: light_tiles(s, fine, out, env)
        if not a.no_props:
            subprocess.run([py, str(HERE.parent/'edges/things.py'), '--points', str(out/'props-p.npz')], check=True, stdout=subprocess.DEVNULL, env=env)
            d = np.load(out/'props-p.npz'); np.savez_compressed(out/'props-l.npz', light=tr.encode(tr.sample(s, d['p'], d['n'], a.samples)))
        if not a.no_lamps:
            import lamps
            lamps.bake(s, tr.lanterns(live=True), out/'lamps.bin', tr.spots())
        if not a.no_shade: tr.shade(s, str(out/'shade.bin'))
    log('LIGHT DONE')


if __name__ == '__main__': main()
