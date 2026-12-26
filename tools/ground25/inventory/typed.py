"""Step 10: heights that are typed into the sources, with what has to happen when the ground there moves.

    python typed.py                 -> typed.json, typed.csv, and the number of every line that this list does not know
    python typed.py 123=-0.21 ...   prints the entries "typed" of a decisions file for groups that move by a value
The lines are found by their text, so the list also holds after the sources have changed."""
import csv
import re
from lib import *

# file, text with the height in brackets, x, z, object of the site whose group it belongs to, what it is
WATER = [
    ('src/fountain.js', r'const height = (86\.636962890625);', 29.683, -45.451, 'Buck Fountain | nozzles and water', 'water of Buck Fountain, plane of its mirror'),
    ('src/fountain-jets.js', r"name:'Buck',x:29\.6308,y:(86\.637),", 29.6308, -45.4003, 'Buck Fountain | nozzles and water', 'jets of Buck Fountain, 15 mm play'),
    ('src/gpu-architecture.js', r'P\.y\.sub\((86\.63696)\)', 29.683, -45.451, 'Buck Fountain | nozzles and water', 'finds the water of Buck Fountain, 15 mm play'),
    ('src/gpu-reflections.js', r'vec3\(29\.683,(86\.63696),-45\.451\)', 29.683, -45.451, 'Buck Fountain | nozzles and water', 'finds the water of Buck Fountain, 15 mm play'),
    ('tools/bake-fountain.mjs', r'center:\[29\.683,(86\.66),-45\.451\]', 29.683, -45.451, 'Buck Fountain | nozzles and water', 'camera of the mirror pictures; only for a new bake'),
    ('src/fountain-jets.js', r"name:'Martha Piper',x:72\.3015,y:(91\.862),", 72.3015, 228.8995, 'Piper | ', 'jets of Martha Piper Fountain'),
    ('src/gpu-architecture.js', r'P\.y\.sub\((91\.862)\)', 72.3015, 228.8995, 'Piper | ', 'finds the water of Martha Piper Fountain, 15 mm play'),
    ('src/pool-surface.js', r'abs\(p\.y-(91\.862)\)', 72.3015, 228.8995, 'Piper | ', 'finds the water of Martha Piper Fountain, 15 mm play'),
    ('src/gpu-architecture.js', r'P\.y\.sub\((91\.996)\)', 76.6755, 228.3065, 'Piper | ', 'finds the calm disc of Martha Piper Fountain, 15 mm play'),
    ('src/pool-surface.js', r'abs\(p\.y-(91\.996)\)', 76.6755, 228.3065, 'Piper | ', 'finds the calm disc of Martha Piper Fountain, 15 mm play'),
    ('src/fountain-jets.js', r"x:1268\.712,y:(86\.131),", 1268.712, 1335.651, '', 'jets of the basin in Wesbrook Village'),
    ('src/fountain-jets.js', r"x:1163\.726,y:(84\.25),", 1163.726, 1489.51, '', 'jets of the splash pad in Brockhouse Park, heads relative to this'),
    ('src/fountain-jets.js', r"x:221\.9005,y:(85\.044),", 221.9005, -519.356, '', 'jets of the Chancellor fountain'),
    ('src/fountain-jets.js', r"'Taylor North',409\.0096,(91\.592),", 409.0096, 863.9712, '', 'spray in the garden pool Taylor North'),
    ('src/fountain-jets.js', r"'Taylor Terrace',424\.4684,(91\.451),", 424.4684, 898.5033, '', 'spray in the garden pool Taylor Terrace'),
    ('src/fountain-jets.js', r"'Mundell North',1298\.7335,(80\.096),", 1298.7335, 1601.6774, '', 'spray in the garden pool Mundell North'),
    ('src/fountain-jets.js', r"'Mundell South',1286\.2779,(80\.033),", 1286.2779, 1631.895, '', 'spray in the garden pool Mundell South'),
]
FLAG = [
    ('src/campus-flag.js', r'Vector3\(-172\.79272,(87\.32752),', -172.79272, -230.28938, 'Crescent | Flag and plinth', 'foot of the flag pole, the moving cloth hangs on it'),
    ('src/campus-flag.js', r'p\[a\+1\]>(105\.16)', -171, -231.6, 'Crescent | Flag and plinth', 'box that takes the cloth of the file away, lower side'),
    ('src/campus-flag.js', r'p\[a\+1\]<(108\.03)', -171, -231.6, 'Crescent | Flag and plinth', 'the same box, upper side'),
    ('tools/campus/atlas_surfaces.py', r'\(y > (105\.16)\)', -171, -231.6, 'Crescent | Flag and plinth', 'the same box in the bake of the light, lower side'),
    ('tools/campus/atlas_surfaces.py', r'\(y < (108\.03)\)', -171, -231.6, 'Crescent | Flag and plinth', 'the same box in the bake of the light, upper side'),
]
# file, text, x, z, what, how it follows, what to do
REST = [
    ('src/sedgewick-grade.js', r'const landing = (89\.34)', -60, -31, 'north landing of the Sedgewick garden, typed over the ground file', 'held', 'The garden (group Sedgewick) stays. If it ever moves, all lines of this kind, tools/campus/atlas_meshes.py and the light need the same change'),
    ('src/sedgewick-grade.js', r'stairCLevel = (89\.50)', -31, 18, 'south landing of the Sedgewick garden above Stair C', 'held', 'as above'),
    ('src/sedgewick-grade.js', r'y < (89\.20) \|\|', -60, -31, 'earth of the wells that is settled at load', 'held', 'as above'),
    ('src/sedgewick-grade.js', r'y > (89\.62)\)', -60, -31, 'the same, upper side', 'held', 'as above'),
    ('tools/campus/atlas_meshes.py', r'np\.where\(z > 0\., (89\.50), 89\.34', -31, 18, 'the same garden in the bake of the light', 'held', 'as above'),
    ('tools/campus/atlas_meshes.py', r'y\[core\] == (89\.50)\)', -31, 18, 'the same', 'held', 'as above'),
    ('tools/tour.mjs', r'terrace\.min>(89\.33999)', -60, -31, 'test of the north landing', 'held', 'none while the garden stays'),
    ('tools/terrace.mjs', r'granite\(u,v\)-(89\.5)\)', -31, 18, 'test of the south landing', 'held', 'none while the garden stays'),
    ('tools/terrace.mjs', r'granite\(-61,-45\)-(84\.5)\)', -22, 12, 'test of the lower court', 'held', 'none while the garden stays'),
    ('tools/campus/planter.mjs', r'highest===quantize\((89\.104)\)', -29, 16, 'tool that corrected the upper planter once', 'held', 'none, do not run it again'),
    ('src/entrances.js', r'\[52\.461,(91\.154),-58\.547\]', 52.461, -58.547, 'seven lamps of the Barber west portal, box of the light they spill', 'building', 'none, the portal is part of the building'),
    ('tools/campus/bake_lamps.py', r'smooth\((91\.8), 93, p', 50.5, -57.5, 'light of the same portal in the bake', 'building', 'none'),
    ('src/buildings.js', r'mod\(vCampus\.y-(87\.22),4\.1\)', 70, -60, 'floors behind the windows of the Barber wings', 'building', 'none'),
    ('src/building-water.js', r'VBL10093:.*?(81\.604)', -261.4, -244.3, 'pool inside a building shell', 'building', 'none'),
    ('src/building-water.js', r'VBL10103:.*?(94\.091)', 650.4, 273.1, 'pool inside a building shell', 'building', 'none'),
    ('src/building-water.js', r'VBL10112:.*?(95\.814)', 875.5, 425.1, 'pool inside a building shell', 'building', 'none'),
    ('src/building-water.js', r'VBL10249:.*?(84\.738)', -267.1, -174.3, 'pool inside a building shell', 'building', 'none'),
    ('src/building-water.js', r'VBL10290:.*?(85\.328)', 265.5, -533.7, 'pool inside a building shell', 'building', 'none'),
    ('src/building-water.js', r'VBL10345:.*?(76\.021)', 1419.7, 1763.6, 'pool inside a building shell', 'building', 'none'),
    ('src/beaty.js', r'Vector3\(193\.6621117,(93\.106),', 193.66, 379.10, 'whale hall of the Beaty museum', 'building', 'none; the ground at its doors has to end at the present level'),
    ('src/beaty-walk.js', r'ground=(93\.106);', 193.66, 379.10, 'floors of the Beaty museum', 'building', 'none; as above'),
    ('tools/campus/export_beaty.py', r'(93\.106), 379\.1004846', 193.66, 379.10, 'the same in the export', 'building', 'none'),
    ('src/atlas-source.js', r'(93\.46)', 193.66, 379.10, 'cellar of the Beaty museum in the light atlas', 'building', 'none'),
    ('tools/campus/atlas_views.py', r'CELLAR = (91\.8)', 193.66, 379.10, 'cellar of the Beaty museum in the bake', 'building', 'none'),
    ('tools/ground-walk-test.mjs', r"35\.205,-43\.537,(86\.44)", 35.205, -43.537, 'test: standing height beside Buck Fountain', 'test', 'expected height plus the change there'),
    ('tools/ground-walk-test.mjs', r"-29\.427,35\.819,(89\.62)", -29.427, 35.819, 'test: standing height on Main Mall South', 'test', 'expected height plus the change there'),
    ('tools/ground-walk-test.mjs', r"251\.999,188\.706,(87\.11)", 251.999, 188.706, 'test: standing height at the Bookstore wall', 'test', 'expected height plus the change there'),
    ('tools/museum-test.mjs', r'state\[3\]-(89\.006)', 193.66, 379.10, 'test: floor of the gallery of the Beaty museum', 'building', 'none'),
]
OUTSIDE = {'ladner-steps', 'ladner-seat', 'ikb-lamp', 'barber-west', 'railing'}
# Heights that are no height of the campus, or lie outside the campus ground
SEEN = [
    dict(file='src/map.js', what='numbers near 90 are places on the screen'), dict(file='src/sound.js', what='sources by x and z only'),
    dict(file='src/starts.json', what='names of places; public/places.json gives x and z; the walker stands on what he finds'),
    dict(file='public/finishes/reflections', what='mirror pictures, chosen by x and z, taken 1.65 m above the ground of that time. A change of some decimetres shifts the mirror image by as much; new pictures only with a new bake'),
    dict(file='public/finishes/gi.json', what='bounce map in plan, no height'), dict(file='src/open-ground.json', what='holes of the ground in plan, no height'),
    dict(file='src/sedgewick-atlas.json', what='boxes of light charts of the Sedgewick garden with heights: valid as long as the garden stays. Ground cells SEC_004_012.8/.9, SEC_004_013.30/.32/.33/.35 have extra charts by box'),
    dict(file='src/receivers.json', what='79 light charts of seats with typed heights: receivers.json of this folder ties each to its group'),
    dict(file='public/finishes/street-lamps.json', what='543 lamps with heights: lamps.json of this folder'),
    dict(file='src/shore-*.js, src/outer-*.js', what='take the height of the campus from ground.sample at run time; the only stored bond is public/shore/ground/faces.json (checksums of the campus cells)'),
]


def line(text, at):
    return text.count('\n', 0, at)+1


def main():
    sys.stdout.reconfigure(encoding='utf8')
    rows, wrong = [], []
    G = json.loads((OUT/'things.json').read_text(encoding='utf8'))['groups'] if (OUT/'things.json').exists() else []
    ground = Ground()

    def group(x, z, y, name):
        """The rigid group the height belongs to: by its object, else the nearest one with water or a fountain"""
        best = None
        for r in G[2:]:
            if not r['pieces']:
                continue
            b = r['box']
            d = float(np.hypot(max(b[0]-x, x-b[2], 0), max(b[1]-z, z-b[3], 0)))
            if d > 2.5 or not r['y'][0]-.8 < y < r['y'][1]+.8:
                continue
            if name and not any(o.startswith(name) for o in r['objects']):
                continue
            s = d+(0 if name or r['why'] in ('water', 'height typed in the sources', 'set by name') else 5)-1e-6*r['pieces']
            if best is None or s < best[0]:
                best = s, r
        return best and best[1]

    def add(file, pattern, x, z, name, what, kind, todo):
        text = (ROOT/file).read_text(encoding='utf8')
        hit = list(re.finditer(pattern, text))
        if len(hit) != 1 and kind not in ('building',) or not hit:
            wrong.append((file, pattern, len(hit)))
            return
        h = hit[0]
        y = float(h.group(1))
        g = ground.at([x], [z])[0]
        r = dict(file=file, line=line(text, h.start(1)), height=y, x=x, z=z, what=what, follows=kind, todo=todo, over_ground=None if np.isnan(g) else round(float(y-g), 2))
        if kind == 'group':
            q = group(x, z, y if name[:8] != 'Crescent' else 88, name)
            r['group'], r['group_name'], r['group_follow'] = (q['id'], q['objects'][0], q['follow']) if q else (None, None, None)
            if not q:
                wrong.append((file, pattern, 'no group'))
            # Text round the number that occurs once in the file, for the key "typed"
            a, b = h.start(1), h.end(1)
            while text.count(text[a:b]) > 1:
                a, b = max(a-1, 0), b+(a == 0)
            r['text'] = [text[a:h.start(1)], h.group(1), text[h.end(1):b]]
        rows.append(r)

    for e in WATER+FLAG:
        add(*e[:5], e[5], 'group', 'add the value of the group to the number, in all lines of the same group' if not e[0].startswith('tools/') else 'the same change, needed only for the next bake')
    for file, pattern, x, z, what, kind, todo in REST:
        add(file, pattern, x, z, '', what, kind, todo)
    text = (ROOT/'src/lighting-views.js').read_text(encoding='utf8')
    for h in re.finditer(r"^\s*'?([\w-]+)'?: \{x:([-\d.]+),z:([-\d.]+),.*?landing:([\d.]+)", text, re.M):
        name, x, z, y = h.group(1), float(h.group(2)), float(h.group(3)), float(h.group(4))
        g = ground.at([x], [z])[0]
        rows.append(dict(file='src/lighting-views.js', line=line(text, h.start(4)), height=y, x=x, z=z, what=f'start view "{name}": level near which the walker looks for a floor',
                         follows='ground' if name in OUTSIDE else 'building', over_ground=None if np.isnan(g) else round(float(y-g), 2),
                         todo='a hint only: change it if the ground there moves by more than 0.3 m, then look at the view once' if name in OUTSIDE else 'none, floor of a room'))
    for f in lists()['rooms']:
        text = site(f['path']).decode('utf8')
        q = json.loads(text)
        x, y, z = q['origin']
        rows.append(dict(file='public/'+f['path'], line=1, height=y, x=x, z=z, what=f"ground floor {q['code']} (origin and walk.floor {q['walk']['floor']})", follows='building', over_ground=None,
                         todo='none, floors of buildings stay; the ground in front of their doors is a matter of doors/doors.json'))
    moves = [a.split('=') for a in sys.argv[1:] if '=' in a]
    if moves:
        out = {}
        for k, v in moves:
            for r in rows:
                if r.get('group') == int(k):
                    a, n, b = r['text']
                    digits = len(n.split('.')[1])
                    out.setdefault(r['file'], []).append([a+n+b, f'{a}{float(n)+float(v):.{digits}f}{b}'])
        print(json.dumps(dict(typed=out), indent=1))
        return
    # Numbers of the sources that look like a height of the campus and are not in the list
    known = {(r['file'], r['line']) for r in rows}
    rest = []
    for p in sorted((ROOT/'src').glob('*.js')):
        for k, t in enumerate(p.read_text(encoding='utf8').splitlines(), 1):
            code = t.split('//')[0]
            if (f'src/{p.name}', k) not in known and re.search(r'(?<![\w.])(?:[6-9]\d|1[01]\d)\.\d{2,}(?![\w%])', code):
                rest.append(dict(file=f'src/{p.name}', line=k, text=t.strip()[:160]))
    rows.sort(key=lambda r: (['group', 'ground', 'held', 'building', 'test'].index(r['follows']), r['file'], r['line']))
    (OUT/'typed.json').write_text(json.dumps(dict(rows=rows, no_height=SEEN, other_numbers=rest), ensure_ascii=False, indent=0), encoding='utf8')
    with open(OUT/'typed.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.writer(f)
        w.writerow('file line height x z follows group group_name over_ground what todo'.split())
        for r in rows:
            w.writerow([r.get(k, '') for k in 'file line height x z follows group group_name over_ground what todo'.split()])
    import collections
    print(len(rows), 'typed heights', dict(collections.Counter(r['follows'] for r in rows)), '; other numbers in src that look alike:', len(rest))
    for w in wrong:
        print('not found:', *w)
    for r in rows:
        if r['follows'] == 'group':
            print(f"{r['file']}:{r['line']} {r['height']} group {r['group']} {r['group_name']} {r['group_follow']} over ground {r['over_ground']}")
    for r in rest:
        print('   ', f"{r['file']}:{r['line']}", r['text'][:120])


if __name__ == '__main__':
    main()
