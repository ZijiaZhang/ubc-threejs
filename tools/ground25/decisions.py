"""The decisions of all areas, joined to one set. README.md describes the keys.

Area files are only the place where an entry is written: every entry counts wherever its
place is, so nothing changes at the border of two areas.

    python tools/ground25/decisions.py                 reads all files, names mistakes
    python tools/ground25/decisions.py --take A B .. [--without "steeper paving" ..]
                  puts the proposals of steps/holds.json, doors/floors-edge.json and inventory/proposals.json
                  into these files, without those whose name begins so. They carry "from"; a second call
                  replaces only entries with "from" and leaves all others alone"""
import csv
from common import *

LISTS = ('hold', 'release', 'sides', 'levels', 'terraces', 'banks', 'needs')
KEYS = LISTS+('groups', 'split', 'doors', 'doors_as_the_map', 'door_places', 'new_buildings', 'typed')
# Keys that are not read
OLD = ('area', 'start', 'map', 'inventory', 'work', 'jobs', 'smooth', 'note', 'about', 'proposed')


def read():
    D = SimpleNamespace(groups={}, split={}, doors={}, door_places={}, new_buildings=[], typed={}, **{k: [] for k in LISTS})
    wrong = []
    for path in sorted(DECISIONS.glob('*.json')):
        q = json.loads(path.read_text(encoding='utf8'))
        name = path.stem
        for k in q:
            if k not in KEYS+OLD:
                wrong.append(f'{path.name}: unknown key "{k}"')
        for k in LISTS:
            for e in q.get(k, []):
                if k != 'needs' and len(e.get('polygon', [])) < 3:
                    wrong.append(f'{path.name}: {k} "{e.get("name")}" has no polygon')
                    continue
                if not np.isfinite([v for p in e.get('polygon', [])+e.get('line', []) for v in p]).all():
                    wrong.append(f'{path.name}: {k} "{e.get("name")}" has a corner or level that is no number')
                    continue
                getattr(D, k).append(dict(e, area=name))
        def one(to, key, value, what):
            if key in to and to[key] != value:
                wrong.append(f'{path.name}: {what} {key} is decided differently in another file')
            to[key] = value
        for k, v in q.get('groups', {}).items():
            one(D.groups, int(k), v, 'group')
        for k, v in q.get('split', {}).items():
            one(D.split, int(k), v, 'split of group')
        for k, v in q.get('doors', {}).items():
            one(D.doors, str(k), v, 'door')
        for k in q.get('doors_as_the_map', []):
            one(D.doors, str(k), 'map', 'door')
        for k, v in q.get('door_places', {}).items():
            one(D.door_places, str(k), v, 'place of door')
        for k in q.get('new_buildings', []):
            if k not in D.new_buildings:
                D.new_buildings.append(k)
        for k, v in q.get('typed', {}).items():
            D.typed.setdefault(k, [])
            D.typed[k] += [p for p in v if p not in D.typed[k]]
    make_room(D)
    # A hold may say itself what is missing there
    for e in D.hold:
        if e.get('needs'):
            x, z = np.mean(e['polygon'], 0)
            D.needs.append(dict(name=e['name'], x=round(float(x), 1), z=round(float(z), 1), needs=e['needs'], why=e.get('why', ''), area=e['area']))
    if wrong:
        raise SystemExit('Mistakes in the decisions:\n  '+'\n  '.join(wrong))
    return D


def make_room(D):
    """Where steps or walls stand now (release with "lists"), the proposals of the lists (entries with "from") end. What
    is left of such a hold keeps its ground, with a short way to it. Fronts with a floor behind them stay as they are"""
    import shapely as sh
    R = [sh.make_valid(sh.Polygon(e['polygon'])) for e in D.release if e.get('lists')]
    if not R:
        return
    T, out = sh.STRtree(R), []
    for h in D.hold:
        P = sh.make_valid(sh.Polygon(h['polygon']))
        near = T.query(P, 'intersects') if 'from' in h and not h['name'].startswith('floor') else []
        if not len(near):
            out.append(h)
            continue
        for p in sh.get_parts(P.difference(sh.union_all([R[k] for k in near]).buffer(1.5)).buffer(-.2).buffer(.2)):
            if p.geom_type == 'Polygon' and p.area > 1.5:
                out.append(dict(h, polygon=[list(c) for c in p.exterior.coords[:-1]], reach=min(h.get('reach') or 2.5, 2.5)))
    D.hold = out


def doors(D):
    """Rows of doors/doors.json (or doors.csv of the trial) with the decisions: id, building, x, z, out_x, out_z,
    threshold, reach and action: 'stay', 'map' or the level of the ground in front. The action holds
    from 0.8 m behind the door to 'depth' in front of it, 'half' to either side"""
    path = DOORS/'doors.json'
    rows = json.loads(path.read_text(encoding='utf8')) if path.exists() else list(csv.DictReader(open(DOORS/'doors.csv', encoding='utf8')))
    out, known = [], set()
    for r in rows:
        id = str(r['door'])
        q = dict(id=id, building=r.get('building') or '')
        for k, none in (('x', None), ('z', None), ('out_x', None), ('out_z', None), ('threshold', None), ('reach', None), ('half', 1.1), ('depth', 1.3)):
            v = r.get(k)
            q[k] = float(v) if v not in (None, '') else none
        if id in D.door_places:
            q.update(zip(('x', 'z', 'out_x', 'out_z', 'threshold'), D.door_places[id]))
        q['action'], q['own'] = D.doors.get(id, r.get('action') or 'stay'), id in D.doors
        if q['x'] is None or q['out_x'] is None:
            continue
        known.add(id)
        out.append(q)
    lost = sorted(set(D.doors)-known)
    if lost:
        print('doors of the decisions that are in no list:', lost)
    return out


# ---- Files
def write(path, d):
    """One line for every entry"""
    line = lambda v: json.dumps(v, ensure_ascii=False)
    out = []
    for k, v in d.items():
        if isinstance(v, list) and v:
            out.append(f'{line(k)}: [\n  '+',\n  '.join(map(line, v))+'\n ]')
        elif isinstance(v, dict) and v:
            out.append(f'{line(k)}: {{\n  '+',\n  '.join(f'{line(a)}: {line(b)}' for a, b in v.items())+'\n }')
        else:
            out.append(f'{line(k)}: {line(v)}')
    path.write_text('{\n '+',\n '.join(out)+'\n}\n', encoding='utf8', newline='\n')


def as_ground(v):
    """The inventory proposes the value the map had below the thing. The thing goes by the ground as decided now"""
    if isinstance(v, list):
        return [as_ground(e) for e in v]
    return dict(v, value='ground', proposed=v['value']) if isinstance(v, dict) and v.get('value') else v


def take(areas, without=()):
    holds = json.loads((DATA/'steps'/'holds.json').read_text(encoding='utf8'))
    things = json.loads((DATA/'inventory'/'proposals.json').read_text(encoding='utf8'))['areas']
    edges = DOORS/'floors-edge.json'
    if edges.exists():
        holds += [e for e in json.loads(edges.read_text(encoding='utf8')) if e['action'] in ('stay', 'value')]
    for a in areas:
        path = DECISIONS/f'{a}.json'
        d = json.loads(path.read_text(encoding='utf8'))
        old = [e for e in d.get('hold', []) if 'from' not in e]
        names = {e['name'] for e in old}
        new = [dict({k: v for k, v in e.items() if k in ('name', 'polygon', 'value', 'reach', 'why', 'needs', 'ids')}, **{'from': 'steps'})
               for e in holds if e['area'] == a and e['name'] not in names and not any(e['name'].startswith(s) for s in without)]
        # The map itself holds the places that need steps or a wall at the present level: they are only listed
        listed = [e for e in new if e.get('needs') and not e.get('value')]
        d['needs'] = [e for e in d.get('needs', []) if 'from' not in e]
        for e in listed:
            x, z = np.mean(e['polygon'], 0)
            d['needs'].append(dict(name=e['name'], x=round(float(x), 1), z=round(float(z), 1), needs=e['needs'], why=e.get('why', ''), **{'from': 'steps'}))
        new = [e for e in new if e not in listed]
        d['hold'] = old+new
        for k in ('groups', 'split'):
            own = {g: v for g, v in d.get(k, {}).items() if not (isinstance(v, dict) and v.get('from')) and g not in d.get('proposed', {}).get(k, [])}
            more = {g: as_ground(v) for g, v in things.get(a, {}).get(k, {}).items() if g not in own}
            d.setdefault('proposed', {})[k] = sorted(more, key=int)
            d[k] = {**own, **more}
        write(path, d)
        print(f"{a}: {len(new)} holds, {len(listed)} places that need steps or a wall, {len(d['proposed']['groups'])} groups, {len(d['proposed']['split'])} splits proposed; {len(old)} holds of its own")
        fronts = DOORS/'fronts.json'
        if fronts.exists():
            for e in json.loads(fronts.read_text(encoding='utf8')):
                if e['area'] == a and e.get('over_30cm'):
                    b = e['box']
                    print(f"   look at the front of {e['building']}: its doors stand {e['median']:+.2f} m off the 2025 ground (x {b[0]:.0f}..{b[2]:.0f} z {b[1]:.0f}..{b[3]:.0f})")


if __name__ == '__main__':
    if '--take' in sys.argv:
        q = sys.argv[sys.argv.index('--take')+1:]
        q, without = (q[:q.index('--without')], q[q.index('--without')+1:]) if '--without' in q else (q, [])
        take(q or list(AREAS), without)
    D = read()
    n = len(doors(D))
    print({k: len(v) for k, v in vars(D).items()}, f'{n} doors')
