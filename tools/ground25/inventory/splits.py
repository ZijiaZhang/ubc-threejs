"""Step 12: groups over ground that changes unevenly: which can follow it in parts, and which are left for a decision.

Rules of the trial: a flight whose steps keep an even rise follows step by step ("levels"); a course of pieces whose
neighbours stay together within 2 cm follows piece by piece ("pieces"), and so do rough stones laid on the ground, where
neighbours may part by 8 cm; what sits on one level takes one value; water, gardens and the rest stay ("hold").
Buck Fountain comes apart as in the trial.
-> splits.json   all sets and all uneven things with the wanted change and the proposal, the largest loss first
-> proposals.json   per area the entries "split" and "groups" in the form of a decisions file"""
import collections
import re
from lib import *
from decide import Change

WALK = (.10, .19)          # rise of a step after the change, metres
EVEN = .025                # the most by which one rise may differ from what it was
GAP = .02                  # the most by which two pieces that touch may part
ROUGH = re.compile(r'^Stones \| (Three curved|Lawn stepping)|stepping stones|boulder|driftwood|\blogs\b', re.I)


def main():
    t0 = time.time()
    T = json.loads((OUT/'things.json').read_text(encoding='utf8'))['groups']
    of = np.load(TMP/'ids.npz')['of']
    z = {k: v for k, v in np.load(TMP/'pieces.npz').items() if k in ('lo', 'hi', 'foot', 'top', 'up', 'area', 'corners')}
    C = Change()
    want = np.array([r['id'] for r in T[2:] if r['pieces'] and (r['follow'] == 'set' or r['follow'] == 'stand' and r['change'][0] is not None and r['change'][2]-r['change'][0] > .10)])
    is_ = np.zeros(65536, bool); is_[want] = True
    p = np.flatnonzero(is_[of] & (z['corners'] > 0))
    p = p[np.argsort(of[p], kind='stable')]
    cut = np.searchsorted(of[p], want), np.searchsorted(of[p], want, side='right')
    pair = np.load(TMP/'contact.npz')['pairs']
    a, b = pair[:, 0], pair[:, 1]
    m = (of[a] == of[b]) & is_[of[a]]
    pair = pair[m]
    pg = of[pair[:, 0]]
    o = np.argsort(pg, kind='stable')
    pair, pg = pair[o], pg[o]
    pcut = np.searchsorted(pg, want), np.searchsorted(pg, want, side='right')
    rows, out = [], collections.defaultdict(lambda: dict(split={}, groups={}))
    where = np.full(len(of), -1)
    for k, id in enumerate(want):
        r, i = T[id], p[cut[0][k]:cut[1][k]]
        lo, hi = z['lo'][i].astype('f8'), z['hi'][i].astype('f8')
        n = 4
        X = lo[:, 0, None, None]+(hi[:, 0]-lo[:, 0])[:, None, None]*np.linspace(0, 1, n)[None, :, None]
        Z = lo[:, 2, None, None]+(hi[:, 2]-lo[:, 2])[:, None, None]*np.linspace(0, 1, n)[None, None, :]
        X, Z = np.broadcast_arrays(X, Z)
        v = C.at(X.ravel(), Z.ravel()).reshape(len(i), -1)
        with np.errstate(all='ignore'):
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                mid, low, top = np.nanmedian(v, 1), np.nanmin(v, 1), np.nanmax(v, 1)
        foot = (z['foot'][i] < .35) & (z['top'][i] > -.6) & np.isfinite(mid)
        q = dict(id=int(id), area=r['area'], group=r['group'], name=r['objects'][0] if r['objects'] else '', follow=r['follow'], why=r['why'], box=r['box'], pieces=r['pieces'], change=r['change'], levels=r['levels'])
        c = r['change']
        size = float(np.hypot(r['box'][2]-r['box'][0], r['box'][3]-r['box'][1]))
        loss = max(abs(c[0] or 0), abs(c[2] or 0)) if r['follow'] == 'set' else (c[2]-c[0])/2
        q['size'], q['loss'] = round(size, 1), round(loss, 2)
        how = None
        water = r['why'] in ('water', 'set by name', 'height typed in the sources')
        if foot.any() and not water and len(i) < 6000:
            # Steps: tops within 5 cm are one step
            tall = hi[:, 1]-lo[:, 1] > .45
            s = np.flatnonzero(~tall)
            s = s[np.argsort(hi[s, 1], kind='stable')]
            if len(s) > 1:
                sets = np.split(s, np.flatnonzero(np.diff(hi[s, 1]) > .05)+1)
                level = np.array([np.median(hi[e, 1]) for e in sets])
                dy = np.array([np.median(mid[e[foot[e]]]) if foot[e].any() else np.nan for e in sets])
                uneven = max((float(np.nanpercentile(top[e[foot[e]]], 90)-np.nanpercentile(low[e[foot[e]]], 10)) for e in sets if foot[e].any()), default=0)
                rise = np.diff(level)
                step = (rise > .08) & (rise < .23)
                if step.sum() >= 2 and step.sum() >= .7*len(rise) and np.isfinite(dy).all():
                    new = rise+np.diff(dy)
                    q['rise'] = [round(float(x), 3) for x in (rise[step].min(), rise[step].max())]
                    q['rise_after'] = [round(float(x), 3) for x in (new[step].min(), new[step].max())]
                    q['along_a_step'] = round(uneven, 2)
                    if WALK[0] <= new[step].min() and new[step].max() <= WALK[1] and np.abs(new-rise)[step].max() <= EVEN and uneven <= .12:
                        how = 'levels'
            # Pieces: neighbours stay together, no piece lies over a step of the change
            if how is None and foot.mean() > .7 and len(i) > 1:
                e = pair[pcut[0][k]:pcut[1][k]]
                where[i] = np.arange(len(i))
                e = where[e]
                apart = np.abs(mid[e[:, 0]]-mid[e[:, 1]]) if len(e) else np.zeros(1)
                apart = apart[np.isfinite(apart)]
                own = float(np.nanpercentile((top-low)[foot], 98))
                q['neighbours_part'] = round(float(apart.max()), 3) if len(apart) else 0
                q['under_a_piece'] = round(own, 2)
                rough = all(ROUGH.search(o) for o in r['objects'])
                if (q['neighbours_part'] <= GAP and own <= .06 or rough and q['neighbours_part'] <= .08 and own <= .20) and foot.all():
                    how = 'pieces'
            if how is None and r['follow'] == 'set' and c[0] is not None and c[2]-c[0] <= .12:
                how = 'value'
        if r['group'] == 'Buck Fountain':
            out[r['area']]['split'][str(id)] = json.loads((TOOL/'trial.json').read_text(encoding='utf8'))['split']['116']
            how = 'parts'
        q['proposal'] = how or ('hold' if r['follow'] == 'set' else 'one value, uneven')
        if how is None and i.size > 1 and any(o.startswith('Stones | Three curved') for o in r['objects']):
            q['hint'] = 'the trial moved these courses piece by piece; neighbours would part by the number given'
        if how == 'levels' or how == 'pieces':
            out[r['area']]['split'][str(id)] = how
        elif how == 'value':
            out[r['area']]['groups'][str(id)] = dict(value=c[1])
        rows.append(q)
    rows.sort(key=lambda q: -(q['loss'] or 0)*min(q['size'], 30))
    (OUT/'splits.json').write_text('[\n'+',\n'.join(json.dumps(q, ensure_ascii=False) for q in rows)+'\n]', encoding='utf8')
    (OUT/'proposals.json').write_text(json.dumps(dict(change_from=C.source, areas={k: out[k] for k in 'ABCDEFGH' if k in out}), indent=1), encoding='utf8')
    n = collections.Counter((q['follow'], q['proposal']) for q in rows)
    print(dict(n), round(time.time()-t0), 's')
    for q in rows[:40]:
        print(q['area'], q['id'], q['name'][:46], q['follow'], '|', q['why'], '|', q['proposal'], 'size', q['size'], 'change', q['change'], 'rise', q.get('rise'), q.get('rise_after'))
    print({k: len([q for q in rows if q['area'] == k and q['proposal'] in ('hold', 'one value, uneven') and q['loss'] > .1]) for k in 'ABCDEFGH'}, 'left for a decision with a loss over 10 cm')


if __name__ == '__main__':
    main()
