"""From the wanted change to the one that is used: pits and heaps of 2025, water, places that would need steps or a
wall, and the rim keep the present ground, with a gentle way to them (the change may grow by 6 cm a metre).
Reads w/wanted.npy and writes change.npy, target.npy, change_wanted.npy, reason.npy, weak.npy, paving_thickness.npy,
holds.json, keep.json, grid.json."""
from build import *
import time


def f_slope(h, s=1.):
    a, b = np.gradient(nd.gaussian_filter(h, s), S)
    return np.hypot(a, b).astype('f4')


def solid(a, has):
    "heights with the nearest value where there is no ground"
    if has.all():
        return a
    ix = nd.distance_transform_edt(~has, return_distances=False, return_indices=True)
    return a[ix[0], ix[1]]


def comps(m, least=0):
    lab, n = nd.label(m)
    if not n:
        return lab, n
    k = np.r_[0, nd.sum(m, lab, np.arange(1, n+1))]/4
    return lab*(k[lab] >= least), n


def edges(kind, has):
    """For the strip on both sides of a road edge: the nearest cell well inside the road (1 m from its edge), and how much
    that one counts: fully on the road and up to 0.5 m beside it, then less, nothing from 2.5 m on"""
    road = np.isin(kind, ROAD) & has
    inner = road & (dist(~road) > 1.)
    side = has & ~np.isin(kind, ROAD+WATER)
    out = dist(road)
    d, (j, i) = nd.distance_transform_edt(~inner, return_indices=True)
    at = np.nonzero((d*S < 4.) & ((road & ~inner) | (side & (out < 2.5))))
    return inner, at, (j[at], i[at]), np.where(road[at], 1., smoothstep((2.5-out[at])/2.)).astype('f4')


def keep_edges(C, E):
    "the road keeps its own change up to the kerb and the ground beside it takes the same: the kerb keeps its height"
    inner, at, near, w = E
    m = nd.gaussian_filter(inner.astype('f4'), 2., truncate=2)
    v = nd.gaussian_filter(np.where(inner, C, 0), 2., truncate=2)/np.maximum(m, 1e-6)
    C = C.copy()
    C[at] += w*(v[near]-C[at])
    return C


def publish(files):
    """Other groups read these files while we work, and Windows does not exchange a file that somebody has open. So all
    are written first and then exchanged together: if one is in use, those already moved go back and all wait. Readers
    never see files of two versions. grid.json is one of them. A file that did not change is left alone."""
    todo = []
    for name, a in files.items():
        to, new = OUT/name, OUT/('_'+name)
        if name.endswith('.npy'):
            if to.exists():
                old = np.load(to, mmap_mode='r')
                same = old.shape == a.shape and old.dtype == a.dtype and all(np.array_equal(old[r], a[r], equal_nan=a.dtype.kind == 'f') for r in rows())
                del old
                if same:
                    continue
            np.save(new, a)
        else:
            new.write_text(a, encoding='utf8')
        todo.append((new, to, OUT/('_old_'+name)))
    for turn in range(240):
        moved = []
        try:
            for new, to, old in todo:
                if to.exists():
                    os.replace(to, old)
                    moved.append((to, old))
        except PermissionError as e:
            for to, old in moved:
                os.replace(old, to)
            if turn == 0:
                say('waiting, in use elsewhere:', Path(e.filename).name)
            time.sleep(5)
            continue
        for new, to, old in todo:
            os.replace(new, to)
        for new, to, old in todo:
            old.unlink(missing_ok=True)
        say('exchanged together:', *[to.name for _, to, _ in todo])
        return
    raise SystemExit('in use for 20 minutes: nothing exchanged, the old version is still whole; the new files are _*')


def main():
    mod, kind, bd, D, rs, why = (load(n) for n in ('mod', 'kind', 'bd', 'wanted', 'rs', 'why0'))
    T25 = load('g25')+load('lift')
    has = np.isfinite(mod)
    free, rim = zone()
    paved = np.isin(kind, ROAD+WALK)
    water = np.isin(kind, WATER)
    zero = ~free | ~has
    why = np.where(~free & has, 14, why).astype('u1')
    say('read')

    # ---- listed pits, heaps and sites
    keep, listed = np.zeros(SHAPE, bool), []
    for p in SET['keep']:
        m = region(p)
        q = m & (np.abs(D) > p['least']) & free
        q = nd.binary_opening(q, disk(.75))
        q = nd.binary_closing(q, disk(2.)) & m
        q = nd.binary_dilation(q, disk(1.5))
        keep |= q
        a = np.abs(D[q & (bd > 0)])
        listed.append({**p, 'm2': int(q.sum()/4), 'largest_change_not_made': round(float(np.percentile(a, 99)), 2) if len(a) else 0})
    why[keep & free] = 13
    # ---- water keeps its level, with 0.6 m around it
    basin = nd.binary_dilation(water & free, disk(.6))
    lab, n = nd.label(basin)
    basins = []
    for i, s in enumerate(nd.find_objects(lab), 1):
        big = tuple(slice(max(q.start-6, 0), q.stop+6) for q in s)
        q = lab[big] == i
        if q.sum() < 20:
            continue
        ring = nd.binary_dilation(q, iterations=5) & ~q & has[big]
        if ring.sum():
            j, k = np.nonzero(q)
            basins.append(dict(x=round(X0+(big[1].start+k.mean()+.5)*S, 1), z=round(Z0+(big[0].start+j.mean()+.5)*S, 1), m2=int(q.sum()/4),
                               ground_beside_wants=round(float(np.median(D[big][ring])), 3)))
    why[basin & free] = 10
    say('listed places', int(keep.sum()/4), 'm2, water', int(basin.sum()/4), 'm2')

    # ---- places that would look or walk worse
    y0 = solid(mod, has).astype('f4')
    s0, s25 = par(f_slope, y0), par(f_slope, np.nan_to_num(T25, nan=60).astype('f4'))
    s0m = par(nd.maximum_filter, s0, size=5)
    # places known to need steps or a wall: ours, and those of the steps part (not its "steeper paving", which is judged here)
    listed_ = [dict(h, source='places.json') for h in SET['hold']]
    # holds.json has what is needed on top of our last version, held-by-map.json what that version held already. A place
    # moves from one to the other as soon as we hold it, so only both together are the whole list.
    f = Path(LOCAL['data'])/'steps'
    if (f/'holds.json').exists():
        listed_ += [dict(h, source='steps') for h in json.loads((f/'holds.json').read_text(encoding='utf8')) if h.get('needs') and not h['name'].startswith('garden')]
    if (f/'held-by-map.json').exists():
        listed_ += [dict(polygon=q, needs=h.get('needs'), source='steps') for h in json.loads((f/'held-by-map.json').read_text(encoding='utf8')) for q in h['polygons'] if len(q) > 2]
    from shapely import Polygon, make_valid
    known = paint([make_valid(Polygon(h['polygon'])) for h in listed_]) > 0
    known = nd.binary_dilation(known, disk(1.)) & has & free
    say(len(listed_), 'places known to need steps or a wall,', int(known.sum()/4), 'm2')
    fixed = zero | keep | basin | known
    held = np.zeros(SHAPE, bool)
    C, E = None, edges(kind, has)
    for r in range(4):
        c = STEEP*dist(fixed | held)
        C = np.sign(D)*np.minimum(np.abs(D), c)
        C = np.where(fixed | held, 0, C).astype('f4')
        C = np.where(fixed | held, 0, par(nd.gaussian_filter, C, sigma=1.)).astype('f4')
        C = np.where(fixed | held, 0, keep_edges(C, E)).astype('f4')
        s1 = par(f_slope, (y0+C).astype('f4'))
        # paving that becomes a ramp, ground that becomes a bank or cliff
        worse = has & free & (bd > .5) & np.where(paved, (s1 > .15) & (s1 > s0m+.05), (s1 > .5) & (s1 > s0m+.15))
        worse = nd.binary_opening(worse, np.ones((2, 2)))
        lab, n = comps(nd.binary_closing(worse, disk(1.)), 1.5)
        say(f'round {r}: {int((lab > 0).sum()/4)} m2 would be steeper than now, held so far {int(held.sum()/4)} m2')
        if r == 3 or not (lab > 0).any():
            break
        new = nd.binary_dilation(lab > 0, disk(1.))
        # a pit or mound enclosed by such an edge stays as a whole
        out = (np.abs(D) > .3) & free & has & ~(new | held | fixed)
        l2, n2 = nd.label(out)
        if n2:
            rim_ = nd.binary_dilation(new | held, disk(.75))
            for i, s in enumerate(nd.find_objects(l2), 1):
                b = tuple(slice(max(q.start-2, 0), q.stop+2) for q in s)
                q = l2[b] == i
                e = nd.binary_dilation(q) & ~q
                if q.sum() < 2400 and (rim_[b] & e).sum() > .5*e.sum():
                    new[b] |= q
        held |= new & ~fixed
    from_list = known & ~(keep | basin)
    held |= from_list
    why[held & free] = 12

    # ---- the list of held places
    lab, n = nd.label(nd.binary_dilation(held, disk(1.5)))
    lab *= held
    held_ = []
    for i, s in enumerate(nd.find_objects(lab), 1):
        if s is None:
            continue
        q = lab[s] == i
        if q.sum() < 8:
            continue
        j, k = np.nonzero(q)
        x, z = X0+(s[1].start+k+.5)*S, Z0+(s[0].start+j+.5)*S
        d = D[s][q]
        held_.append(dict(id='M%04d' % i, source='list of steps and walls' if from_list[s][q].mean() > .5 else 'slope', x=round(float(x.mean()), 1), z=round(float(z.mean()), 1), box=[round(float(v), 1) for v in (x.min(), z.min(), x.max(), z.max())], m2=round(q.sum()/4, 1),
                         paved=round(float(paved[s][q].mean()), 2), wanted_p5=round(float(np.percentile(d, 5)), 2), wanted_p95=round(float(np.percentile(d, 95)), 2),
                         slope_now=round(float(np.percentile(s0[s][q], 90)), 2), slope_2025=round(float(np.percentile(s25[s][q], 90)), 2), to_building=round(float(bd[s][q].min()), 1)))
    held_.sort(key=lambda r: -max(abs(r['wanted_p5']), abs(r['wanted_p95']))*r['m2'])
    holds_text = '[\n'+',\n'.join(json.dumps(r) for r in held_)+'\n]'
    keep_text = json.dumps(dict(listed=listed, water=basins), indent=0)
    say(len(held_), 'places held')

    # ---- result
    target = np.where(has, mod+D, np.nan).astype('f4')
    near_tree = ~paved & (load('s25')-load('g25') > .25) & (np.abs(T25-load('g16')-load('lift16')) > .4)
    weak = np.isin(why, [1, 2, 3, 4, 6, 7, 8, 9, 10, 12, 13]) | near_tree | ~has
    why[~has] = 11
    lev = json.loads((OUT/'level.json').read_text())
    grid_text = json.dumps(dict(
        version=time.strftime('%Y-%m-%d %H:%M:%S'), version_note='all files of map/ that change are exchanged together',
        corner=[X0, Z0], step=S, shape=list(SHAPE), order='row = z (south), column = x (east); cell centre = corner + (index + 0.5) * step; bilinear between centres',
        units='metres, web frame (y up)', level_offset_2025=round(lev['field']['p50']/100, 3), level_offset_note='a smooth field, lift.npy; this is only its median', plan_shift=[0, 0],
        files=dict(change='add this to present heights; 0 at the rim, on water, at held places', change_wanted='the change without holds and without the way to the rim', target='bare ground (below the paving slabs) as wanted, without holds; NaN where the page has no ground',
                   weak='true = careful value, see reason', reason='code per cell, see reasons', paving_thickness='smoothed height of thin paving over the bare ground; top of paving = target + this', lift='level offset of the 2025 survey'),
        reasons=WHY, fade='the change grows by at most %.2f m a metre from places that stay' % STEEP), indent=1)
    publish({'change.npy': C.astype('f4'), 'change_wanted.npy': np.where(free, D, 0).astype('f2'), 'target.npy': target, 'reason.npy': why, 'weak.npy': weak,
             'paving_thickness.npy': rs.astype('f2'), 'lift.npy': load('lift').astype('f2'),
             'holds.json': holds_text, 'keep.json': keep_text, 'grid.json': grid_text})
    q = has & free & (bd > 0)
    say('campus outside buildings %.1f ha: change over 3 cm %.3f, 10 cm %.3f, 25 cm %.3f, 50 cm %.3f; largest %.2f %.2f; held %.2f ha, weak %.3f' % (
        q.sum()/4e4, *[(np.abs(C[q]) > v).mean() for v in (.03, .1, .25, .5)], C.min(), C.max(), held.sum()/4e4, weak[q].mean()))


if __name__ == '__main__':
    with ProcessPoolExecutor(2) as pool:
        import build
        build.POOL = pool
        main()
