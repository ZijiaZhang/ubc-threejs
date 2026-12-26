"""Live site and run side by side for new steps and walls: one picture file per place, live left, new right.
    python pairs.py <run folder> <out folder> <A..H | ids ..> [--air] [--most N]
<run folder>: public/ (and src/) as area.sh writes it. Places come from the measured list (local.json, key
"measured"), only those the run has built if there is a report.json in it. One stands on the walk 4 to 11 m in front
of the foot of a flight or of the low side of a wall, found by the page's own walking code, with nothing in between;
where there is no such place, on the other side. --most N: only the N most visited places. Day, desktop, the same standpoint and light for both.
--air adds the cutting of the 2025 air photo with an arrow at the standpoint (key "air" of local.json: folder with
photo.py). Those sheets are for looking at on this computer only: never into a commit."""
import argparse
import math

import pictures
import views
from lib import *
from PIL import Image, ImageDraw, ImageFont

WAY = dict(north=(0, -1), south=(0, 1), east=(1, 0), west=(-1, 0))


def target(q):
    """middle of the foot or of the wall and the direction one looks from"""
    if q['kind'] == 'steps' and q.get('foot') and q.get('top'):
        f, t = (np.mean([p[:2] for p in q[k]], 0) for k in ('foot', 'top'))
        d = f-t
    elif q.get('line') and q.get('high_side'):
        a = np.array([p[:2] for p in q['line']], 'f8')
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(a, axis=0).T))]
        f = np.array([np.interp(s[-1]/2, s, a[:, k]) for k in (0, 1)])
        up = np.sum([WAY[w] for w in q['high_side'].split('-')], 0)
        e = np.array([-(a[-1]-a[0])[1], (a[-1]-a[0])[0]])          # square to the line
        d = -e*np.sign(e@up or 1)
    else:
        return
    d = d/max(np.hypot(*d), 1e-6)
    return dict(id=q['id'], name=f"{q.get('near') or ''}, {'steps' if q['kind'] == 'steps' else q['is']} {q['id']} ({q['place']})".strip(', '), x=round(float(f[0]), 2), z=round(float(f[1]), 2), out=np.round(d, 3).tolist(), far=[6, 4.5, 8, 10])


def aim(T, out):
    a, b = out/'targets.tmp', out/'aimed.tmp'
    a.write_text(json.dumps(T))
    subprocess.run(['node', str(HERE/'aim.mjs'), str(a), str(b)], check=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    R = json.loads(b.read_text())
    a.unlink(), b.unlink()
    good = []
    for t in R:
        best = views.sight(t, t.pop('tries', []), -4)
        if best:
            good.append({**t, **best})
    return good


def air(v, px):
    sys.path.insert(0, SET['air'])
    import photo
    x, z, yaw, _ = v['view']
    c = (x+v['x'])/2, (z+v['z'])/2
    size = max(18., 2.6*math.hypot(x-v['x'], z-v['z']))
    im = photo.view(*c, size, px, plain=True)
    d, k = ImageDraw.Draw(im), px/size
    at = lambda a, b: ((a-c[0]+size/2)*k, (b-c[1]+size/2)*k)
    u = np.array([-math.sin(yaw), -math.cos(yaw)])
    n = np.array([-u[1], u[0]])
    a, b = np.array([x, z]), np.array([x, z])+u*size*.12
    for w, ink in ((9, 'black'), (5, 'yellow')):
        d.line([at(*a), at(*(b-u*size*.03))], ink, w)
        e = 1.25 if ink == 'black' else 1
        d.polygon([at(*(b+u*size*.012*(e-1)*3)), at(*(b-u*size*.045*e+n*size*.022*e)), at(*(b-u*size*.045*e-n*size*.022*e))], ink)
    return im


def choose(run, what, most, out):
    """the things to look at and a standpoint for each"""
    built = None
    if (run/'report.json').exists():
        built = {r['id'] for r in json.loads((run/'report.json').read_text(encoding='utf8'))['rows'] if r['built']}
    left_out = json.loads((HERE.parent/'steps'/'left-out.json').read_text(encoding='utf8'))
    f = Path(SET['data'])/'reality'/'reality.json'      # how much a place is visited, by its distance to the main walks
    visits = {q['place']: q['visits'] for q in json.loads(f.read_text(encoding='utf8'))['places']} if f.exists() else {}
    Q, seen = [], set()
    for q in json.loads(Path(SET['measured']).read_text(encoding='utf8')):
        one = q.get('build_once') or q['id']
        if not (q['id'] in what or q['area'] in what and q['use'].startswith('build') and (built is None or q['id'] in built)) or one in seen or q['id'] in left_out:
            continue
        t = target(q)
        if t:
            seen.add(one)
            Q.append(dict(t, place=q['place'], visits=visits.get(q['place'], 0)))
    if most < len(Q):                                 # the most visited places, one thing of each: steps before walls
        first = {}
        for t in sorted(Q, key=lambda t: ', steps ' not in t['name']):
            first.setdefault(t['place'], t)
        Q = sorted(first.values(), key=lambda t: -t['visits'])[:most]
    V = aim(Q, out)
    left = [t for t in Q if t['id'] not in {v['id'] for v in V}]
    if left:                                          # from the other side
        V += aim([{**t, 'out': [-c for c in t['out']]} for t in left], out)
    lost = [t['id'] for t in Q if t['id'] not in {v['id'] for v in V}]
    print(len(V), 'places;', 'no clear place to stand: '+' '.join(lost) if lost else '', flush=True)
    return V


def shoot(run, V, out, soon=False):
    """the new pictures; above laid ground one has to land on it, not in the hollow below"""
    f = out.parent/'landing.tmp'
    f.write_text(json.dumps(V))
    subprocess.run([sys.executable, str(HERE.parent/'steps'/'landing.py'), str(run), str(f)], check=True, stdin=subprocess.DEVNULL)
    V = json.loads(f.read_text())
    f.unlink()
    pictures.shoot(run, V, out, soon)


def sheets(V, live, new, out, with_air):
    font, w, h = ImageFont.truetype('arial.ttf', 24), 960, 600
    for v in V:
        A = [Image.open(d/'day'/f"{v['id']}.jpg").convert('RGB').resize((w, h), Image.LANCZOS) for d in (live, new)]
        if with_air:
            A.append(air(v, h))
        s = Image.new('RGB', (sum(p.width for p in A)+6*(len(A)-1), h+38), 'white')
        d, x = ImageDraw.Draw(s), 0
        d.text((8, 5), v['name'], 'black', font)
        for p, name in zip(A, ('live', 'new', 'air photo 2025')):
            s.paste(p, (x, 38))
            d.rectangle((x+8, 46, x+20+d.textlength(name, font), 76), 'black')
            d.text((x+14, 47), name, 'white', font)
            x += p.width+6
        s.save(out/f"{v['id']}.jpg", quality=88)
    (out/'places.json').write_text(json.dumps(V, indent=1))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('run', type=Path), a.add_argument('out', type=Path), a.add_argument('what', nargs='+')
    a.add_argument('--live', action='store_true', help='only the pictures of the live site'), a.add_argument('--air', action='store_true'), a.add_argument('--most', type=int, default=999)
    a = a.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    # Starting takes the page one to three minutes on a busy computer: a long wait before it counts as stuck, and long turns
    os.environ.setdefault('LIMIT', '1200'), os.environ.setdefault('STALL', '240')
    V = choose(a.run, a.what, a.most, a.out)
    pictures.shoot('before', V, a.out/'live', False)
    if a.live:
        return
    for f in (a.out/'new').rglob('*.jpg'):             # the run may have changed under the same name
        f.unlink()
    shoot(a.run, V, a.out/'new')
    sheets(V, a.out/'live', a.out/'new', a.out, a.air)


if __name__ == '__main__':
    main()
