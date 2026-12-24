"""The homes of the outer map.

    python homes.py <work folder> [ids ...] [--parts <folder>] [--jobs 4]

Reads lots.json and ground.json of the work folder (lots.py, ground.mjs), the drives
of the lots (parts/edges/openings.json, --openings) if they are there, and
writes <parts>/homes/<id>.npz with a near and a far version, solid.json for
the walker and homes.json (type, floor, doors, garages) for drives, paths and
the map. The survey number is the seed: the same home comes out every time.
"""
import json, math, os, sys, traceback
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'load')]
from kernel import *
from style import Builder, Roofing, pick
from parts import door
from types10 import TYPES, rest

# share of the houses in per cent, north / rest (homes.md 1; the flat share follows the survey)
SHARE = dict(stucco=(14, 17), colonial=(9, 14), ranch=(12, 16), tudor=(7, 12), cottage=(4, 10), midcentury=(11, 11), modern=(15, 7), prairie=(11, 7), craftsman=(4, 6), villa=(12, 1))
WANT = dict(  # eave and ridge over the ground, pitch, plan area, liked forms
    stucco=(5.8, 8.0, 19, 220, 'hip'), colonial=(5.4, 8.2, 25, 175, 'gable'), ranch=(2.9, 4.6, 15, 230, 'hip'), tudor=(3.8, 8.6, 38, 180, 'gable'), cottage=(3.0, 7.2, 38, 150, 'gable'),
    midcentury=(5.0, 6.5, 13, 210, 'gable'), modern=(6.0, 6.0, 0, 270, 'flat'), prairie=(6.2, 7.8, 12, 280, 'hip'), craftsman=(5.2, 8.6, 30, 210, 'gable'), villa=(6.6, 8.8, 17, 430, 'hip'))
GOLDEN = 61803


def facts(b):
    p = max(b['parts'], key=lambda q: q['length'] * q['width']); run = p['cap'] or min(p['length'], p['width']) / 2 if p['form'] == 'hip' else p['width'] / 2
    return p, p['eave'] - b['ground'], p['ridge'] - b['ground'], 0. if p['form'] == 'flat' else math.degrees(math.atan2(p['ridge'] - p['eave'], run)), p['length'] * p['width']


def assign(lots):
    """Every home gets the type that fits its measured shape best, while the
    shares seen in the streets are kept and neighbours differ."""
    from scipy.optimize import linear_sum_assignment
    out = {b['id']: 'garage' for b in lots if b['use'] == 'outbuilding'}; rows = [b for b in lots if b['id'] not in out]
    for north in (True, False):
        g = [b for b in rows if (b['region'] != 'uel_middle') == north]; flat = sum(facts(b)[0]['form'] == 'flat' for b in g) / max(1, len(g)); share = {t: s[0 if north else 1] for t, s in SHARE.items()}
        share['modern'] = max(share['modern'], .62 * flat * 100); k = sum(share.values()); slots = []
        for t, s in share.items(): slots += [t] * int(math.ceil(s / k * len(g)) + 1)
        C = np.zeros((len(g), len(slots)))
        for i, b in enumerate(g):
            p, e, r, pitch, a = facts(b); rng = np.random.default_rng(b['id'] * 7 + 3)
            for t in SHARE:
                E, R, P, A, form = WANT[t]; c = abs(e - E) * .75 + abs(r - R) * .5 + abs(pitch - P) * .06 + abs(math.log(a / A)) * 1.1 + rng.normal(0, .5)
                if p['form'] == 'flat': c += 0 if t == 'modern' else 1.6 if t in ('midcentury', 'ranch') else 2.4 if t == 'villa' else 7
                else: c += 5 if t == 'modern' else 0 if p['form'] == form else .7
                if t in ('ranch',) and e > 4.2: c += 3
                if t in ('colonial', 'stucco', 'prairie', 'villa') and e < 4.0: c += 3
                if t in ('tudor', 'cottage') and pitch < 20: c += (20 - pitch) * (.12 if t == 'tudor' else .22)
                if t in ('tudor', 'cottage', 'craftsman') and min(p['length'], p['width']) < 8.2: c += 1.5
                C[i, [j for j, s in enumerate(slots) if s == t]] = c
        for i, j in zip(*linear_sum_assignment(C)): out[g[i]['id']] = slots[j]
    return out


def grid(q):
    h = np.array([np.nan if v is None else v for v in q['h']], float).reshape(q['nz'], q['nx'])
    if np.isnan(h).any():
        from scipy.ndimage import distance_transform_edt
        i = distance_transform_edt(np.isnan(h), return_distances=False, return_indices=True); h = h[tuple(i)]
    x0, z0, s = q['x0'], q['z0'], q['step']

    def y(x, z):
        u, v = min(max((x - x0) / s, 0), q['nx'] - 1.001), min(max((z - z0) / s, 0), q['nz'] - 1.001); i, j = int(u), int(v); u -= i; v -= j
        return float((h[j, i] * (1 - u) + h[j, i + 1] * u) * (1 - v) + (h[j + 1, i] * (1 - u) + h[j + 1, i + 1] * u) * v)
    return y


def front(b, p):
    a = math.radians(p['angle'] + 90 * b['front']); return np.array([math.cos(a), math.sin(a)])


def shape(s): return Polygon(s['corners'])


def ahead(p, f, others):
    """How much of the ground before the front of a part is taken by other buildings, 0 to 1, and the part that takes most."""
    c = np.array(p['corners']); r = np.array([-f[1], f[0]]); d = float((c @ f).max()); s0, s1 = float((c @ r).min()) + .3, float((c @ r).max()) - .3
    strip = Polygon([f * (d + a) + r * s for a, s in ((.4, s0), (.4, s1), (3., s1), (3., s0))]); hit = [(shape(s).intersection(strip).area, k) for k, s in enumerate(others)]
    return sum(a for a, _ in hit) / strip.area, others[max(hit)[1]] if hit and max(hit)[0] > 0 else None


def face(b, p):
    """The main part and its front. A wing that stands before the front becomes
    the front itself; where a neighbour does, the house looks to another side."""
    f = front(b, p); own = [s for s in b['parts'] if s is not p]; share, s = ahead(p, f, own)
    if share > .5 and s['length'] * s['width'] > 75:
        turn = max(range(4), key=lambda q: float(front(dict(front=q), s) @ f)); g = front(dict(front=turn), s)
        if ahead(s, g, [q for q in b['parts'] if q is not s])[0] < .5: return s, turn
    every = own + b.get('beside', [])
    if ahead(p, f, every)[0] > .5: return p, min(((b['front'] + q) % 4 for q in (0, 1, 3, 2)), key=lambda q: round(ahead(p, front(dict(front=q), p), every)[0], 1))
    return p, b['front']


def late_door(B):
    """A plain front door where the design found no room for its own: a window gives way."""
    frame = (*B.sash.frame[:3], PLASTER); leaf = door((*pick(B.rng, ((52, 54, 58), (132, 84, 52), (122, 34, 34))), PLASTER), frame, None, panels='slot')
    for b in [b for b in B.house.bodies if b.stands]:
        u0, u1 = B.range(b.name, 'front'); row = b.holes.get(FRONT, [])
        for u in sorted(np.linspace(u0 + .8, u1 - .8, 24), key=lambda u: abs(u - (u0 + u1) / 2)) if u1 - u0 > 1.7 else ():
            s = B.s(b.name, 'front', u); keep = row[:]; row[:] = [o for o in row if abs(o['s'] - s) > o['w'] / 2 + .75 or o.get('door')]
            if B.entry(b.name, 'front', u, leaf, 1.02, 2.1, 1.8, 1.2): return
            row[:] = keep


def annex(B, k, p, f, kind):
    """A further measured part: a wing or an attached garage in the same skin."""
    fr0, keep = B.fr, (B.A, B.D, B.eave, B.ridge, B.form, B.axis, B.floors, B.n, B.knee, B.attic, B.capd); a = math.radians(p['angle']); u = np.array([math.cos(a), math.sin(a)])
    turn = max(range(4), key=lambda q: float(rot(u, q) @ f)); B.fr = Frame((p['x'], p['z']), rot(u, turn)); ends = turn % 2 == 0
    B.A, B.D = (p['width'], p['length']) if ends else (p['length'], p['width']); eave, ridge = p['eave'], max(p['ridge'], p['eave']); axis = 'd' if ends else 'a'; form = p['form']; name = f'part{k}'
    if form != 'flat' and ridge - eave < .3: form = 'flat'
    B.form, B.axis = form, axis; g = float(np.mean(B.along(-B.A / 2, B.A / 2, B.D / 2 + .6, B.D / 2 + .6)))
    floors = [y for y in keep[6] if y + 2.35 < eave - B.t] or [min(g + .1, eave - B.t - 2.3)]
    while floors[-1] + 2.95 + 2.35 < eave - B.t: floors.append(floors[-1] + 2.95)
    B.floors, B.n, B.eave, B.knee = floors, len(floors), eave, 0; B.attic = eave
    flat = form == 'flat'; par = flat and kind in ('modern', 'villa', 'stucco')
    B.body(name, -B.A / 2, B.A / 2, -B.D / 2, B.D / 2, form, eave, ridge, axis, 0 if par else .5 if kind not in ('colonial', 'cottage') else .35, hipcap=p['cap'] if form == 'hip' else 0., roof=Roofing(B.rng, 'felt') if flat else B.roof if B.roof.kind != 'felt' else Roofing(B.rng, 'asphalt'), **(dict(parapet=.3, coping=B.fascia) if par else {}))
    if p['length'] * p['width'] < 110 and eave - g < 4 and B.rng.random() < .55 and not B.garages:
        from types10 import garage, trims
        w = trims(B); B.drive(name, 'front', 0, garage(shaded(w, .96), w, lights=B.rng.random() < .5), min(4.8, B.A - 1.8), 2.1)
    for s in ('front', 'right', 'left', 'back'): B.fill(name, s, sizes=((1.5, 1.3), (1.1, 1.3)), every=3.5, chance=.8, shutters=False)
    if form == 'gable':
        for s in (('right', 'left') if axis == 'a' else ('front', 'back')): B.gable_window(name, s, 1., 1.)
    B.fr = fr0; B.A, B.D, B.eave, B.ridge, B.form, B.axis, B.floors, B.n, B.knee, B.attic, B.capd = keep


def rot(u, k): return [u, np.array([-u[1], u[0]]), -u, np.array([u[1], -u[0]])][k % 4]


def make(job, bias=0.):
    b, kind, q = job; ground = grid(q); p, turn = face(b, facts(b)[0]); b = {**b, 'front': turn}; rng = np.random.default_rng(b['id'] * GOLDEN % 2 ** 32 + 11); f = front(b, p); ends = b['front'] % 2 == 0
    A, D = (p['width'], p['length']) if ends else (p['length'], p['width']); B = Builder(rng, Frame((p['x'], p['z']), f), ground); B.kind = kind; B.seed = b['id'] * 7919 + 17; B.bias = bias; B.taken = unary_union([shape(s) for s in b['parts'] + b.get('beside', []) if s is not p])
    B.eave, B.ridge, B.form, B.axis, B.capd = p['eave'], max(p['ridge'], p['eave']), p['form'], 'd' if ends else 'a', p['cap']
    if B.form != 'flat' and B.ridge - B.eave < .3: B.form = 'flat'
    B.survey(A, D); slope = 0. if B.form == 'flat' else (B.ridge - B.eave) / max(1., p['cap'] or min(A, D) / 2)
    lift = max(0., float(np.median(B.side['front'])) + (2.5 if B.form == 'flat' else 2.42 - .5 * slope) - B.eave); B.eave += lift; B.ridge = max(B.ridge, B.eave + (0 if B.form == 'flat' else min(.9, B.ridge - p['eave'] + .28))); m = 1 if rng.random() < .5 else -1
    way = {}
    for o in b.get('open', []):   # where the drive and the path of the lot meet the front (openings.json)
        at, d = np.array([o['x'], o['z']]) - B.fr.c, np.array(o['dir']); k = float(d @ B.fr.f)
        if k < -.5: way.setdefault(o['kind'], float((at + d * (D / 2 - at @ B.fr.f) / k) @ B.fr.r))
    if 'drive' in way:
        a = way['drive']; m = 1 if a > 0 else -1; B.wants = True if abs(a) < A / 2 - .8 else False if abs(a) > A / 2 + .4 else None
    elif 'path' in way and abs(way['path']) > .5: m = -1 if way['path'] > 0 else 1
    TYPES[kind](B, m)
    if not B.doors and kind != 'garage': late_door(B)
    for k, s in enumerate(sorted((s for s in b['parts'] if s is not p), key=lambda s: -s['length'] * s['width'])): annex(B, k + 1, s, f, kind)
    B.redo(np.random.default_rng(b['id'] * 7919 + 7))
    if b['id'] not in (154, 236): B.deck(np.random.default_rng(b['id'] * 7919 + 9))   # a hedge and a drive lie there
    if kind != 'garage': B.high = B.high_row(np.random.default_rng(b['id'] * 7919 + 5))
    B.cellar(np.random.default_rng(b['id'] * 7919 + 15))
    B.relieve(np.random.default_rng(b['id'] * 7919 + 13))
    B.furnish(np.random.default_rng(b['id'] * 7919 + 3)); B.lived(np.random.default_rng(b['id'] * 7919 + 11))
    if not B.doors and kind != 'garage': late_door(B)
    if getattr(B, 'sunk', 0) > .02 and bias < .9: return make(job, bias + B.sunk + .04)
    near_, far = B.build(True), B.build(False); h = B.house
    plan = unary_union([Polygon(o.ring).buffer(.04, join_style=2) for o in h.bodies if o.solid and getattr(o, 'stands', False)] + [c for c in B.clear if c is not None]).buffer(.05, join_style=2).buffer(-.05, join_style=2)
    outline = [np.array(g.simplify(.05).exterior.coords)[:-1].round(2).tolist() for g in pieces(plan, .5)]
    # what the survey says against what stands there
    ea = [o for o in h.bodies if o.name == 'main'][0]; hull = np.concatenate([o.foot for o in h.bodies]); eaves = Polygon(p['corners'])
    deck = {'deck': [[round(float(v), 2) for v in q] for q in B.decked[1].exterior.coords[:-1]]} if hasattr(B, 'decked') else {}
    info = dict(**deck, beds=B.beds(), lamps=B.lamps, lift=round(lift, 2), id=b['id'], type=kind, region=b['region'], floor=round(B.F, 2), storeys=B.n, eave=round(p['eave'], 2), ridge=round(p['ridge'], 2), front=[round(float(v), 3) for v in f], x=round(p['x'], 2), z=round(p['z'], 2), doors=B.doors, garages=B.garages,
                near=len(near_['tri']), far=len(far['tri']), windows=sum(1 for o in h.bodies for i, r in o.holes.items() if i != 'gutters' for w in r), top=float(near_['xyz'][:, 1].max()),
                out=round(max([0.] + [float(max(0, Polygon(o.foot).difference(eaves.buffer(.5, join_style=2)).area)) for o in h.bodies if not o.name.startswith('part') and o.solid]), 2))
    return info, near_, far, outline, [(np.asarray(a).tolist(), np.asarray(c).tolist(), float(r)) for a, c, r in B.ramps]


def run(job):
    try: return make(job)
    except Exception: return job[0]['id'], job[1] + ' ' + ' < '.join(q.strip()[:150] for q in traceback.format_exc().splitlines()[-8:] if '^^' not in q and 'File' not in q or 'homes' in q and 'File' in q).replace(os.path.dirname(os.path.abspath(__file__)), '')


def main():
    import outer_codec as oc
    args = sys.argv[1:]; opt = {k: args[args.index(k) + 1] for k in ('--parts', '--jobs', '--openings') if k in args}; work = args[0]; rest_ = args[1:]
    for k in opt: i = rest_.index(k); del rest_[i:i + 2]
    lots = json.load(open(os.path.join(work, 'lots.json'))); ground = json.load(open(os.path.join(work, 'ground.json'))); kinds = assign(lots); ids = set(map(int, rest_))
    ways = opt.get('--openings') or os.path.join(work, '..', 'parts', 'edges', 'openings.json')
    if os.path.exists(ways):
        for o in json.load(open(ways))['openings']: next((b for b in lots if b['id'] == o['house']), {}).setdefault('open', []).append(o)
    for b in lots:   # what stands close by on the next lot
        me = unary_union([shape(s) for s in b['parts']]); b['beside'] = [s for o in lots if o is not b and math.hypot(o['x'] - b['x'], o['z'] - b['z']) < 60 for s in o['parts'] if shape(s).distance(me) < 5]
    parts = os.path.join(opt.get('--parts') or os.path.join(work, '..', 'parts'), 'homes'); os.makedirs(parts, exist_ok=True)
    jobs = [(b, kinds[b['id']], ground[str(b['id'])]) for b in lots if not ids or b['id'] in ids]; infos, outlines, ramps, bad, seen = [], [], [], 0, set()
    with ProcessPoolExecutor(int(opt.get('--jobs', 4))) as pool:
        for r in pool.map(run, jobs, chunksize=4):
            if len(r) == 2: bad += 1; r[1].split('<',1)[1] in seen or print('HOME', r[0], r[1]); seen.add(r[1].split('<',1)[1]); continue
            info, near_, far, outline, rr = r; oc.write_object(os.path.join(parts, f"{info['id']:03d}.npz"), near_, far); infos.append(info); outlines += outline
            ramps += [dict(a=[round(v, 3) for v in a], b=[round(v, 3) for v in c], r=round(q, 2)) for a, c, q in rr]
    if not ids:
        for f in os.listdir(parts):
            if f.endswith('.npz') and int(f[:3]) not in {i['id'] for i in infos}: os.remove(os.path.join(parts, f))
        oc.write_solid(os.path.join(parts, 'solid.json'), outlines=outlines, walls=[], ramps=ramps); json.dump([q for i in infos for q in i.pop('lamps')], open(os.path.join(parts, 'lamps.json'), 'w')); json.dump({i['id']: i.pop('beds') for i in infos}, open(os.path.join(parts, 'beds.json'), 'w')); json.dump(infos, open(os.path.join(parts, 'homes.json'), 'w'), indent=0)
    if not infos: return
    n = np.array([i['near'] for i in infos]); f = np.array([i['far'] for i in infos])
    print(len(infos), 'homes,', bad, 'failed; near', int(n.sum()), 'mean', round(n.mean()), 'max', n.max(), '; far', int(f.sum()), 'mean', round(f.mean()), 'max', f.max())
    from collections import Counter
    c = Counter(i['type'] for i in infos)
    for t in c: r = [i for i in infos if i['type'] == t]; print(f"{t:11s} {len(r):3d}  near {np.mean([i['near'] for i in r]):5.0f} max {max(i['near'] for i in r):5d}  far {np.mean([i['far'] for i in r]):4.0f}  windows {np.mean([i['windows'] for i in r]):4.1f}  lifted {sum(i['lift'] > .3 for i in r)}  no door {sum(not i['doors'] for i in r)}  garages {sum(bool(i['garages']) for i in r)}")


if __name__ == '__main__': main()
