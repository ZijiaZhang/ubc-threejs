"""A verdict by rule for every door and for every place where the steps or the landing of a door reach the ground:
doors.json for the ground tool, doors.csv to look at (format: README.md of the exchange folder).
Sills, floors and steps never move, so the ground in front has to fit them.  All in metres, seen from the door:
  step   last fixed level (sill, landing or lowest tread) minus the ground beside it now, more than 0 = one steps down
  to     the same if the ground were as in 2025
  rise   what the map wants the ground in front to move by (map/change_wanted.npy, 1 to 3 m out)
  raw    the same straight from the survey, where it sees the ground free of walls and roofs"""
import csv
from collections import Counter
from base import *
from measure import AT

AT = np.array(AT)
LEVEL = (-.5, .07)       # step at a door that counts as level.  Many leaves of the model start below the paving; that shows only if
SEEN = 1.9               # less than this of the leaf is left above the ground
TREAD = (-.04, .22)      # step from a landing or tread
SAME = .03               # a smaller change is no change
SLOPE = .083             # steepest way to a door that needs no steps
UP = .36                 # what a visitor can step up, src/walk.js


def num(v):
    return np.array([np.nan if q is None else q for q in v]+[np.nan]*(len(AT)-len(v)), 'f8')


def look(q, foot):
    """What the rule works with"""
    st, g, y, top, clear = (num(q.get(k) or []) for k in ('stand', 'ground', 'y25', 'roof25', 'clear'))
    on = np.array(list((q.get('on') or '').ljust(len(AT), 'x')))
    s = q['sill'] if foot else q.get('level')
    soil = np.isin(on, ['g', 'p'])
    walk = np.where(soil, st, g)
    r = dict(sill=s, g=g, y=y, walk=walk)
    near = soil & (AT >= (.05 if foot else .15)) & (AT <= .8)
    if not near.any():
        near = np.isfinite(g) & (AT <= 1)
    if s is None or not near.any():
        return r
    r['near'] = float(np.median(walk[np.flatnonzero(near)[:3]]))
    r['step'] = s-r['near']
    # Survey: free of walls, not under a roof, and only where one stands on the ground, not on a deck over it
    ok = np.isfinite(y) & np.isfinite(walk) & (clear > .8) & ~((top-y > 2) & (clear < 2.2)) & soil
    m = ok & (AT >= 1) & (AT <= 3)
    r['weak'] = m.sum() < 2
    if r['weak']:
        m = ok & (AT <= 6)
    if not m.any():
        m = np.isfinite(y) & np.isfinite(walk) & soil & (AT <= 4)
    if m.any():
        r['raw'] = float(np.median((y-walk)[m]))
        r['rise'] = r['raw']
    want, move, code = (num(q.get(k) or []) for k in ('want', 'move', 'code'))
    m = np.isfinite(want) & (AT >= .75) & (AT <= 3) & (soil | ~np.isfinite(st))
    if m.any():
        r['rise'], r['will'] = float(np.median(want[m])), float(np.median(move[m]))
        r['held'] = bool(np.isin(code[m], [3, 10, 12, 13, 14]).mean() > .5)
        if r['held'] and not (code[m] == 12).any():
            r['rise'] = 0.                                           # pits, water, yards, rim: the present ground is right
    if 'rise' in r:
        # Level at the door if everything in front moved by that much
        r['to'] = r['step']-r['rise']
    return r


def verdict(r, foot, sure, top=None):
    """(verdict, action, reach, reason).  Action: stay, map, or the level of the ground in front"""
    what = 'landing or tread' if foot else 'sill'
    if r.get('step') is None:
        return 'unknown', 'stay', 2.5, 'no ground in front'
    step, rise, to = r['step'], r.get('rise'), r.get('to')
    lo, hi = TREAD if foot else LEVEL
    if not foot and (not sure or top is None or top-r['near'] < SEEN):
        lo = -.04
    reach = lambda v, k=.06: round(float(np.clip(1.2+abs(v)/k, 2.2, 7)), 1)
    if rise is None:
        return ('unknown', 'stay', 2.5, 'level today, no ground of 2025 in front') if lo <= step <= hi else ('unknown', 'stay', 2.5, '%s %.0f cm over the ground, no ground of 2025 in front' % (what, 100*step))
    cm = lambda v: '%.0f cm' % (100*abs(v))
    if lo <= step <= hi:
        if abs(rise) <= SAME:
            return 'fits', 'stay', 2.2, 'level today and in 2025'
        R, w = reach(rise), np.isfinite(r['walk'])
        y = np.interp([1.3, 1.3+R], AT[w], r['walk'][w])
        now, new = abs(y[1]-y[0])/R, abs(y[1]+rise-y[0])/R
        if new <= max(SLOPE, now+.01):
            return 'ease', 'stay', R, 'level today, %s %s further out' % (cm(rise), 'higher' if rise > 0 else 'lower')
        if abs(rise) <= UP:
            return 'hold the landing', 'stay', 7., 'level today, 2025 %s %s: %.0f %% slope if led over' % (cm(rise), 'higher' if rise > 0 else 'lower', 100*new)
        return 'needs steps', 'stay', 7., 'level today, 2025 %s %s' % (cm(rise), 'higher' if rise > 0 else 'lower')
    if step < lo:                                                    # ground over the sill
        # Lowered only as far as 2025 asks for it, never below the sill
        if to > UP:
            return 'needs steps', 'stay', reach(rise), 'ground %s over the %s, 2025 %s below' % (cm(step), what, cm(to))
        if rise < -SAME and -step <= .7:
            v = max(r['sill']-.01, r['near']+rise)
            return 'set to sill', round(v, 3), reach(v-r['near']), 'ground %s over the %s, 2025 %s %s' % (cm(step), what, cm(to), 'over' if to < 0 else 'below')
        if -step <= .3:
            return ('fits' if abs(rise) <= SAME else 'hold the landing'), 'stay', reach(rise), 'ground %s over the %s and not lower in 2025: stays' % (cm(step), what)
        return 'needs steps', 'stay', reach(rise), 'ground %s over the %s, 2025 %s: the building stands low or steps down are missing' % (cm(step), what, cm(to))
    best = max(to, .1 if foot else .015)                             # ground below the sill
    if step <= .7 and best <= UP-.1 and best < step-.03:
        return 'raise' if best > .07 else 'set to sill', round(r['sill']-best, 3), reach(step-best), 'ground %s below the %s, 2025 only %s' % (cm(step), what, '%.0f cm' % (100*to))
    if step <= UP:
        if rise >= -SAME:
            return 'fits', 'stay', 2.2, 'one step of %s today and in 2025' % cm(step)
        return ('ease' if abs(rise) <= .15 else 'hold the landing'), 'stay', reach(rise), 'one step of %s, 2025 %s lower' % (cm(step), cm(rise))
    if step <= 1.6:
        return 'needs steps', 'stay', reach(rise), '%s %s over the ground, no steps in the model' % (what, cm(step))
    return 'unknown', 'stay', reach(rise), '%s %.1f m over the ground: upper floor, dock or a wrong match' % (what, step)


def kind(q, r, feet):
    w = q.get('way') or {}
    g = r['g'][AT >= 4]
    if not feet and not w.get('at_once') and .7 < (r.get('step') or 0) < 1.6 and (q['width'] or 1) > 1.9:
        return 'loading'
    if r.get('near') is not None and np.isfinite(g).any() and np.nanmedian(g)-r['near'] > .9:
        return 'sunken'
    if feet:
        d = w['high']-w['low']
        return 'with steps' if min(abs(f['sill']-(r['sill'] or f['sill'])) for f in feet) > .12 or d > .5 else 'landing'
    return 'flat' if w.get('at_once') else 'closed off'


def together(rows):
    """Doors side by side with one sill get one answer; a level next to a door that stays needs room for the slope"""
    P = np.array([[q['x'], q['z'], q['out_x'], q['out_z']] for q in rows])
    done = set()
    for i, q in enumerate(rows):
        if i in done or q['threshold'] is None or q['action'] == 'map':
            continue
        group, todo = {i}, [i]
        while todo:
            a = todo.pop()
            for b in np.flatnonzero((np.hypot(P[:, 0]-P[a, 0], P[:, 1]-P[a, 1]) < 3) & (P[:, 2:]@P[a, 2:] > .9)):
                b = int(b)
                if b not in group and rows[b]['threshold'] is not None and abs(rows[b]['threshold']-rows[a]['threshold']) < .06 and rows[b]['action'] != 'map' and rows[b]['room'] == rows[a]['room']:
                    group.add(b)
                    todo.append(b)
        done |= group
        levels = [rows[k]['action'] for k in group if not isinstance(rows[k]['action'], str)]
        if len(group) > 1 and levels and len(levels) < len(group):
            if len(levels)*2 < len(group):
                for k in group:
                    if not isinstance(rows[k]['action'], str):
                        rows[k].update(action='stay', verdict='hold the landing', why=rows[k]['why']+'; the doors beside it are level and stay')
            else:
                v = round(float(np.median(levels)), 3)
                for k in group:
                    if isinstance(rows[k]['action'], str) and rows[k]['near'] is not None and abs(rows[k]['near']-v) < .3:
                        rows[k].update(action=v, verdict='set to sill', reach=max(rows[j]['reach'] for j in group), why=rows[k]['why']+'; same level as the doors beside it')
    for i, q in enumerate(rows):
        if isinstance(q['action'], str) or q['near'] is None:
            continue
        for j in np.flatnonzero(np.hypot(P[:, 0]-P[i, 0], P[:, 1]-P[i, 1]) < 5):
            o = rows[j]
            if j == i or o['action'] == 'map' or o['near'] is None or abs(o['near']-q['near']) > 1.2:
                continue
            move = 0 if o['action'] == 'stay' else o['action']-o['near']
            room = np.hypot(*(P[j, :2]-P[i, :2]))-.6
            if abs(q['action']-q['near']-move) > .12*max(room, .3)+.02:
                q.update(action='stay', verdict='hold the landing', why=q['why']+f"; no room for a slope to door {o['door']}")
                break


def lists(out):
    """look.json: doors to look at, per area, the most visited first; yards.json: docks, yards and doors below the ground"""
    kinds = {'Main': 3, 'MainAccessible': 2.5, 'MainSubBuilding': 2, 'Secondary': 1.5, 'Tertiary': 1, 'Exit': .3, '': .2}
    count = Counter(o['building'] for o in out if o['kind'] not in ('foot', 'room'))
    rooms = {o['building'] for o in out if o['kind'] == 'room'}
    look = {a: [] for a in 'ABCDEFGH'}
    for o in out:
        w = abs(o['rise'] or 0)
        why = []
        if o['verdict'] == 'needs steps':
            why.append('needs steps')
        elif o['verdict'] == 'unknown':
            why.append('unclear')
        elif o['verdict'] == 'hold the landing' and w > .12:
            why.append('held against %+.0f cm' % (100*(o['rise'] or 0)))
        elif not isinstance(o['action'], str) and abs(o['action']-o['near']) > .1:
            why.append('ground typed %+.0f cm' % (100*(o['action']-o['near'])))
        elif o['found'] in ('none', 'wall') and o['type'] in ('Main', 'MainSubBuilding', 'MainAccessible', 'Secondary') and o['kind'] != 'foot':
            why.append('main door of the register not found in the model')
        elif (o['away'] or 0) > 3.5 and o['kind'] != 'foot':
            why.append('model door %.1f m from the register' % o['away'])
        if o['raw'] is not None and o['rise'] is not None and abs(o['raw']-o['rise']) > .25 and why:
            why.append('map and survey differ by %.0f cm' % (100*abs(o['raw']-o['rise'])))
        if why:
            s = kinds.get(o['type'], 0)*(1.4 if o['building'] in rooms else 1)*min(2, .7+count[o['building']]/15)+min(w, 1)
            look[o['area']].append(dict(door=o['door'], building=o['building'], type=o['type'], x=o['x'], z=o['z'], out_x=o['out_x'], out_z=o['out_z'], rank=round(float(s), 2), verdict=o['verdict'], step=o['step'], rise=o['rise'], raw=o['raw'], what='; '.join(why), why=o['why']))
    for a in look:
        look[a].sort(key=lambda o: -o['rank'])
    (OUT/'look.json').write_text(json.dumps(look, ensure_ascii=False, allow_nan=False).replace('}, {', '},\n {'), encoding='utf8')
    print('to look at:', {a: len(v) for a, v in look.items()})
    # Buildings that stand on another level than the ground of 2025 in front of their doors: hold the whole front
    front = {}
    for o in out:
        if o['kind'] != 'room' and o['rise'] is not None and o['step'] is not None and -.5 < o['step'] < .25 and o['action'] != 'map':
            front.setdefault((o['area'], o['building']), []).append(o)
    fronts = []
    for (a, b), q in front.items():
        v = np.array([o['rise'] for o in q])
        if abs(np.median(v)) > .2 or (np.abs(v) > .3).sum() > 1:
            fronts.append(dict(area=a, building=b, doors=len(q), median=round(float(np.median(v)), 3), low=round(float(v.min()), 3), high=round(float(v.max()), 3), by_map=round(float(np.median([o['will'] or 0 for o in q])), 3),
                               box=[round(float(f([o[k] for o in q])), 1) for f, k in ((min, 'x'), (min, 'z'), (max, 'x'), (max, 'z'))], over_30cm=[o['door'] for o in q if abs(o['rise']) > .3]))
    fronts.sort(key=lambda o: (o['area'], -abs(o['median'])*min(o['doors'], 4)))
    (OUT/'fronts.json').write_text(json.dumps(fronts, ensure_ascii=False).replace('}, {', '},\n {'), encoding='utf8')
    print(len(fronts), 'buildings on another level than 2025 in front of their doors')
    yards = [dict(door=o['door'], building=o['building'], area=o['area'], kind=o['kind'], x=o['x'], z=o['z'], threshold=o['threshold'], near=o['near'], rise=o['rise'], will=o['will'], raw=o['raw'], held_by_map=o['held'], action=o['action'], verdict=o['verdict'])
             for o in out if o['kind'] in ('sunken', 'loading')]
    yards.sort(key=lambda o: -abs(o['will'] or 0))
    (OUT/'yards.json').write_text(json.dumps(yards, ensure_ascii=False, allow_nan=False).replace('}, {', '},\n {'), encoding='utf8')


def main():
    D = json.loads((WORK/'doors1.json').read_text())
    F = json.loads((WORK/'feet1.json').read_text())
    P = json.loads((WORK/'rooms1.json').read_text())
    lim = lambda v: None if v is None or not np.isfinite(v) else round(float(v), 3)
    at = lambda v, t: lim(np.interp(t, AT[np.isfinite(v)], v[np.isfinite(v)])) if np.isfinite(v).any() else None
    shells = {b['uid'] for b in json.loads((PUBLIC/'buildings/index.json').read_text())}
    feet = {}
    for f in F:
        feet.setdefault(f['door'].split('/')[0], []).append(f)
    out = []
    for q in D:
        ff, way = feet.get(q['door'], []), q.get('way') or {}
        if q['how'] == 'panel' and not ff and not way.get('at_once'):
            q.update(how='wall', level=next((v for v in q['ground'][1:5] if v is not None), None), stand=[], on='')      # a window over a plinth
            way = dict(way, at_once=True)
        r = look(q, False)
        q['way'] = way
        k = kind(q, r, ff)
        keep = round(float(np.clip(1.2+abs(r.get('will') or 0)/.06, 2.2, 7)), 1)
        if q['how'] == 'none' and q['uid'] not in shells:
            v = 'not in the model', 'map', 2.2, 'the building is not in the model'
        elif q['how'] == 'none':
            v = 'not in the model', 'stay', keep, 'neither door nor wall of the model at this place; there may be a door near by, so the ground stays'
        elif ff:
            v = 'over steps', 'stay', 2.2, 'floor or steps in front, see %s' % ', '.join(f['door'] for f in ff)
        elif not way.get('at_once') and way.get('floor', 0) > 100:
            v = 'over steps', 'stay', 2.2, 'opens on a deck or terrace, no way down within 9 m'
        elif q['how'] == 'wall' and way.get('at_once'):
            v = 'no door in the model', 'stay', keep, 'only a wall or a window found at the place of the register; the ground stays'
        else:
            v = verdict(r, False, q['how'] == 'leaf', q['top'])
        room = next((p['room'] for p in P if p['uid'] == q['uid'] and np.hypot((p['inner'][0]+p['outer'][0])/2-q['x'], (p['inner'][1]+p['outer'][1])/2-q['z']) < 2.2), None)
        for row, w, rr, foot in [(q, v, r, False)]+[(f, None, None, True) for f in ff]:
            if foot:
                rr = look(row, True)
                w = verdict(rr, True, q['how'] == 'leaf')
            name, act, reach, why = w
            if q['how'] != 'leaf' and not isinstance(act, str):
                name, act, why = 'hold the landing', 'stay', 'only a pane or a wall, perhaps no door: '+why
            if room and not isinstance(act, str):
                name, act, why = 'hold the landing', 'stay', 'way into a room that can be entered, its floor stays: '+why
            wide = row['width'] or 1.2
            out.append(dict(
                door=row['door'], building=q['building'], uid=q['uid'], area=row['area'], type=q['type'], status=q['status'],
                x=row['x'], z=row['z'], out_x=row['nx'], out_z=row['nz'], width=round(wide, 2), threshold=None if act == 'map' else lim(rr['sill']),
                action=act, reach=reach, half=round(max(1.1 if not foot else .6, wide/2+.3), 2), depth=1.3,
                verdict=name, why=why, kind='foot' if foot else k, room=room, found=q['how'], away=q['away'],
                step=lim(rr.get('step')), to=lim(rr.get('to')), rise=lim(rr.get('rise')), raw=lim(rr.get('raw')), will=lim(rr.get('will')), held=rr.get('held', False), near=lim(rr.get('near')), weak=bool(rr.get('weak', True)),
                now=[at(rr['g'], t) for t in (.5, 1.5, 3)], y2025=[at(rr['y'], t) for t in (.5, 1.5, 3)], register=q['register']))
    for p in P:
        r = look(p, False)
        far = r.get('will') is not None and abs(r['will']) > .02
        out.append(dict(door=p['door'], building=p['building'], uid=p['uid'], area=p['area'], type='', status='way into a room',
                        x=p['x'], z=p['z'], out_x=p['nx'], out_z=p['nz'], width=round(p['width'], 2), threshold=lim(p['sill']),
                        action='stay', reach=round(float(np.clip(1.2+abs(r.get('will') or 0)/.06, 2.5, 7)), 1), half=round(max(1.1, p['width']/2+.3), 2), depth=2.,
                        verdict='hold the landing' if far else 'fits', why='way into a room: 2 cm at most at its threshold'+(', the map wants %+.0f cm in front' % (100*r['will']) if far else ''),
                        kind='room', room=p['room'], found='room', away=None, step=lim(r.get('step')), to=lim(r.get('to')), rise=lim(r.get('rise')), raw=lim(r.get('raw')), will=lim(r.get('will')),
                        held=r.get('held', False), near=lim(r.get('near')), weak=bool(r.get('weak', True)), now=[at(r['g'], t) for t in (.5, 1.5, 3)], y2025=[at(r['y'], t) for t in (.5, 1.5, 3)], register=None))
    together(out)
    (OUT/'doors.json').write_text(json.dumps(out, ensure_ascii=False, allow_nan=False).replace('}, {', '},\n {'), encoding='utf8')
    with open(OUT/'doors.csv', 'w', newline='', encoding='utf8') as f:
        c = csv.DictWriter(f, [k for k in out[0] if k not in ('now', 'y2025', 'register')], extrasaction='ignore')
        c.writeheader()
        c.writerows(out)
    lists(out)
    for title, part in (('doors', [o for o in out if o['kind'] not in ('foot', 'room')]), ('feet of steps and landings', [o for o in out if o['kind'] == 'foot'])):
        print(len(part), title, '; levels typed', sum(not isinstance(o['action'], str) for o in part))
        for k, n in Counter(o['verdict'] for o in part).most_common():
            print('  %5d %s' % (n, k))
    print(Counter(o['kind'] for o in out))


if __name__ == '__main__':
    main()
