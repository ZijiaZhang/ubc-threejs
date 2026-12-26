"""Hold entries for the ground tool out of the regions of hold.py, tried together on the
whole campus on top of the holds of the map part, and more rounds for paving that still
gets worse. Writes steps/holds.json, w/combined.json.
python lists.py [tiles]"""
import warnings
from collections import Counter
from scipy import ndimage as nd
import shapely as sh
from lib import *
from bulk import STEP
from worse import whole, steep, flag, HARD, X0, Z0

warnings.filterwarnings('ignore', category=RuntimeWarning)
# places settled by hand: the garden below the clock tower waits for its steps and wall
GARDEN = [
    dict(name='garden: bank below the clock tower', polygon=[[-6, -62], [6, -64], [20, -46], [16, -38], [4, -40], [-4, -52]], ids=['UBC-5785'], needs='wall',
         why='terrace 86.7 above path 84.7 in 2025; the model has no wall there'),
    dict(name='garden: steps up to the clock tower terrace', polygon=[[11, -44.5], [18.5, -51.5], [21.5, -47], [20, -40.5], [11.5, -39.5]], ids=['UBC-5785'], needs='steps',
         why='8 steps in three short flights, 84.57 to 85.99; the ground alone would become a ramp'),
    dict(name='garden: old stair', polygon=[[-14.5, -26], [-9, -23.5], [-3.5, -33.5], [1.5, -34], [3.5, -38.5], [9.5, -39.3], [9.5, -43], [0, -44], [-3, -38.5], [-9.5, -37.5]], ids=['UBC-6547'], needs='steps',
         why='the old stair objects follow the 2016 heights and cannot take the 2025 shape; to be replaced')]


def outline(mask, x0, z0):
    """polygon round the true cells"""
    j, i = np.nonzero(mask)
    x, z = x0+i*STEP, z0+j*STEP
    g = sh.union_all(sh.box(x, z, x+STEP, z+STEP)).buffer(.3, join_style='mitre').buffer(-.3, join_style='mitre')
    g = sh.union_all([sh.Polygon(q.exterior) for q in sh.get_parts(g)]).simplify(.36)
    return [q for q in sh.get_parts(g) if q.area > .5]


def inside(g, shape, at=(0, 0)):
    """at: first row and column of a window"""
    b = g.bounds
    x0, z0 = X0+at[1]*STEP, Z0+at[0]*STEP
    i0, j0 = max(int((b[0]-x0)/STEP)-1, 0), max(int((b[1]-z0)/STEP)-1, 0)
    i1, j1 = min(int((b[2]-x0)/STEP)+2, shape[1]), min(int((b[3]-z0)/STEP)+2, shape[0])
    X, Z = np.meshgrid(x0+(np.arange(i0, i1)+.5)*STEP, z0+(np.arange(j0, j1)+.5)*STEP)
    return j0, i0, sh.intersects_xy(g, X, Z)


def apply(F, H, at=(0, 0)):
    """the tool's rule: C = F (1-most) + mixed most, weight smooth(1 - d / reach); F = change
    of the map part with its own holds"""
    most, num, den = np.zeros(F.shape, 'f4'), np.zeros(F.shape, 'f4'), np.zeros(F.shape, 'f4')
    for h in H:
        j0, i0, m = inside(sh.Polygon(h['polygon']), F.shape, at)
        p = int(h['reach']/STEP)+2
        a = np.pad(m, p)
        w = smooth(1-nd.distance_transform_edt(~a)*STEP/h['reach']).astype('f4') if m.any() else a*0.
        y0, x0 = max(j0-p, 0), max(i0-p, 0)
        y1, x1 = min(j0-p+a.shape[0], F.shape[0]), min(i0-p+a.shape[1], F.shape[1])
        s = slice(y0, y1), slice(x0, x1)
        w = w[y0-j0+p:y1-j0+p, x0-i0+p:x1-i0+p]
        most[s] = np.maximum(most[s], w)
        num[s] += w*h.get('value', 0.)
        den[s] += w
    return F*(1-most)+num/np.maximum(den, 1e-6)*most, most


def reach_of(F, open_, g, v):
    j0, i0, m = inside(g, F.shape)
    q = np.abs(F[j0:j0+m.shape[0], i0:i0+m.shape[1]][m & open_[j0:j0+m.shape[0], i0:i0+m.shape[1]]]-v)
    return round(float(np.clip(1.2+(np.percentile(q, 98) if len(q) else 0)/.075, 1.5, 12.)), 1)


def main():
    A = whole(*(sys.argv[1:2] or ['tiles']))
    y0, F, kind = A['y0'], np.nan_to_num(A['c']), A['kind']
    raw = nd.gaussian_filter(np.nan_to_num(A['raw']), .5)
    M = np.nan_to_num(A['m'])
    F[kind == 254] = 0
    M[kind == 254] = 0
    hard, open_, ok = np.isin(kind, HARD), kind < 250, np.isfinite(y0)
    y0 = np.where(kind == 254, np.nan, y0)     # no slope across the wall of a building
    s0 = steep(y0)
    reg = np.load(W/'regions.npz')['reg']
    box = nd.find_objects(reg)
    FL = {r['id']: r for r in rows('flights.csv')}
    seen_, free, by_map = seen(), [], []
    WL = {r['id']: r for r in rows('walls.csv')}
    H = []
    for h in GARDEN:
        g = sh.Polygon(h['polygon'])
        H.append(dict(name=h['name'], area=area_of(g.centroid.x, g.centroid.y), polygon=h['polygon'], reach=max(reach_of(F, open_, g, 0.), 6.), why=h['why'], needs=h['needs'], ids=h['ids']))
    for r in json.loads((W/'regions.json').read_text()):
        T = r['tries']
        real = [seen_[i] for i in r['ids'] if i in seen_]
        if real and len(real) == len(r['ids']) and all(q['ground'] == 'slope is right' for q in real):
            free += r['ids']                   # a real slope: the ground may take it
            continue
        s = box[r['region']-1]
        G = outline(reg[s] == r['region'], X0+s[1].start*STEP, Z0+s[0].start*STEP)
        # with the holds of the map part in place: none needed, present ground, or moved as one piece?
        w = tuple(slice(max(q.start-32, 0), q.stop+32) for q in s)
        cut = [dict(polygon=np.round(sh.get_coordinates(g.exterior)[:-1], 2).tolist(), g=g) for g in G]
        best = None
        for how, v in (('map', None), ('zero', 0.), ('piece', T['piece']['value'])):
            C = M[w] if v is None else apply(M[w], [dict(polygon=h['polygon'], reach=reach_of(M, open_, h['g'], v), value=v) for h in cut], (w[0].start, w[1].start))[0]
            q = flag(s0[w], steep(y0[w]+C), kind[w])
            q = float((q & hard[w]).sum()/4+.35*(q & ~hard[w]).sum()/4)
            e = float(np.abs(C-F[w])[open_[w]].mean())
            if best is None or q < best[1]-.5 or q < best[1]+.25 and e < best[2]-.02:
                best = how, q, e, v
        how, _, _, v = best
        fl = [i for i in r['ids'] if i in FL]
        needs = 'steps' if any(FL[i]['in_model'] in ('missing', 'partly') for i in fl) else 'wall' if any(WL[i]['upright_in_model'] != 'yes' for i in r['ids'] if i in WL) else None
        if how == 'map':
            by_map.append(dict(ids=r['ids'], needs=needs, polygons=[h['polygon'] for h in cut]))
            continue
        for h in cut:
            g = h['g']
            h = dict(name='steps '+'+'.join(r['ids'][:3])+('+' if len(r['ids']) > 3 else ''), area=area_of(g.centroid.x, g.centroid.y), polygon=h['polygon'],
                     reach=reach_of(M, open_, g, v), why=f"paving or ground would get steeper than today ({r['was']} to {T['follow']['steepest']})", ids=r['ids'])
            if real:
                h['seen'] = '; '.join(f"{q['place']}: {q['real']}, {q['ground']}" for q in real)
            if v:
                h['value'] = v
            if needs:
                h['needs'] = needs
            H.append(h)

    def score(C, what):
        m = flag(s0, steep(y0+C), kind)
        lab, n = nd.label(m & hard, np.ones((3, 3)))
        big = nd.sum(m & hard, lab, np.arange(1, n+1))/4 if n else np.zeros(0)
        e = np.abs(C-raw)[open_ & ok & hard]
        d = dict(paved=round(float((m & hard).sum()/4)), soft=round(float((m & ~hard).sum()/4)), paved_places_1m2=int((big >= 1).sum()), paved_over_5cm_from_survey=round(float((e > .05).mean()), 4), over_10cm=round(float((e > .10).mean()), 4), over_20cm=round(float((e > .20).mean()), 4))
        print(what.ljust(34), d)
        return m, d
    out = {}
    m, out['today'] = score(F*0, 'present ground')
    m, out['follow'] = score(F, 'everything follows')
    m, out['map'] = score(M, 'holds of the map part')
    C, most = apply(M, H)
    m, out['lists'] = score(C, f'{len(H)} holds of the lists')
    # what is left on paving: hold it too, larger each round
    n0 = len(H)
    for k in range(3):
        lab, n = nd.label(nd.binary_dilation(m & hard, iterations=2), np.ones((3, 3)))
        size = nd.sum(m & hard, lab, np.arange(1, n+1))/4
        for t, s in enumerate(nd.find_objects(lab)):
            if size[t] < 2 and k == 0 or size[t] < 1:
                continue
            for g in outline(lab[s] == t+1, X0+s[1].start*STEP, Z0+s[0].start*STEP):
                H.append(dict(name=f'steeper paving {k+1}-{t+1}', area=area_of(g.centroid.x, g.centroid.y), polygon=np.round(sh.get_coordinates(g.exterior)[:-1], 2).tolist(), reach=round(min(reach_of(M, open_, g, 0.)*(1+.25*k), 14.), 1),
                              why='paving would get steeper than today and over 0.20; no step or wall on the lists here', ids=[], round=k+1))
        C, most = apply(M, H)
        m, out[f'round{k+1}'] = score(C, f'round {k+1}: {len(H)} holds')
    out['held_paving_m2'] = round(float((most > .5)[hard & ok].sum()/4))
    out['paving_m2'] = round(float((hard & ok).sum()/4))
    out['holds'] = dict(listed=n0, other=len(H)-n0, by_area=Counter(h['area'] for h in H), needs=Counter(h.get('needs') or '-' for h in H))
    out['follows_a_real_slope'], out['held_by_the_map'] = free, by_map
    print({k: out[k] for k in ('held_paving_m2', 'paving_m2', 'holds')})
    C[kind == 254] = np.nan_to_num(A['m'])[kind == 254]
    np.save(W/'combined.npy', C.astype('f4'))
    (OUT/'held-by-map.json').write_text('[\n'+',\n'.join(json.dumps(q) for q in by_map)+'\n]\n', encoding='utf8')
    (W/'combined.json').write_text(json.dumps(out, indent=1))
    text = ',\n'.join(json.dumps(h, ensure_ascii=False) for h in H)
    (OUT/'holds.json').write_text('[\n'+text+'\n]\n', encoding='utf8')


if __name__ == '__main__':
    main()
