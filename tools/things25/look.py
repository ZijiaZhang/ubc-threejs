"""Live and new side by side from the same standpoint at eye height, beside the 2025 air photo.

    python look.py <public in> <overlay out> <folder for sheets> [--again [NN ...]]

Goes to the places along the main walks where place.py changed most (QUOTA) and stands on a way with an open
view, found by the page's own walking code. The air photo is turned so that the view goes up; rings mark
what was placed: yellow new, blue moved, red taken away. --again keeps the places and takes only the new
pictures again, all or the numbers given. The sheets are for looking at on this computer: never into a commit."""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'ground25'/'tests'))
import pictures
import views
from lib import *
import shapely as sh
from PIL import Image, ImageDraw, ImageFont

QUOTA = {'Main Mall': 6, 'University Boulevard and bus loop': 5, 'East Mall': 4, 'West Mall': 3, 'Memorial Road': 1, 'Agronomy Road': 2, 'Wesbrook Village centre': 3}
CONE, FAR = math.radians(36), 24.


def weight(cls):
    return .45 if cls in ('bollards', 'big stones') else 1.


def run_folder(public, over, out):
    """one run as the tests want it: the overlay over the given ground, as links"""
    run = out/'run'
    shutil.rmtree(run, ignore_errors=True)
    base, layers = Path(SET['present']).resolve(), [Path(q) for q in public.split(';')]
    for top in (over, *layers):
        for f in Path(top).rglob('*'):
            to = run/'public'/f.relative_to(top)
            if not f.is_file() or to.exists() or top is not over and top.resolve() == base:
                continue
            to.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(f, to)
            except OSError:
                shutil.copyfile(f, to)
    for q in layers:
        if (q.parent/'src').is_dir() and not (run/'src').exists():
            shutil.copytree(q.parent/'src', run/'src')
    return run


def places(N, out, factor):
    """targets: the things with most others around them, not close to each other"""
    T = []
    for walk, most in QUOTA.items():
        L = [n for n in N if n['walk'] == walk]
        p = np.array([(n['x'], n['z']) for n in L])
        w = np.array([weight(n['cls']) for n in L])
        d = np.hypot(*(p[:, None]-p[None]).transpose(2, 0, 1))
        kinds = np.array([len({(L[k]['what'], L[k]['cls']) for k in np.flatnonzero(q < 12)}) for q in d])
        s, k = (np.exp(-(d/9)**2)*w).sum(1)+.8*kinds, 0
        near = np.exp(-(d/9)**2)*w
        while k < most*factor and s.max() > 0:
            i = int(s.argmax())
            c = (near[i][:, None]*p).sum(0)/near[i].sum()
            i = int(np.hypot(*(p-c).T).argmin())
            T.append(dict(id=f'{len(T)+1:02}', name=walk, rank=k, x=float(p[i, 0]), z=float(p[i, 1]), far=[8, 6, 10, 12, 14]))
            s[np.hypot(*(p-c).T) < 38], k = -1, k+1
            s[i] = -1
    a, b = out/'targets.tmp', out/'aimed.tmp'
    a.write_text(json.dumps(T))
    subprocess.run(['node', str(HERE/'aim.mjs'), str(a), str(b)], check=True, stdin=subprocess.DEVNULL)
    R = json.loads(b.read_text())
    a.unlink(), b.unlink()
    ways = [j['pts'] for g in sorted((Path(SET['data'])/'tests'/'present').glob('ways.[A-H].json')) for j in json.loads(g.read_text(encoding='utf8')) if len(j['pts']) > 1]
    ways = sh.STRtree([sh.LineString(np.array(q)[:, :2]) for q in ways])
    V, p, w = [], np.array([(n['x'], n['z']) for n in N]), np.array([weight(n['cls']) for n in N])
    for walk, most in QUOTA.items():
        done = 0
        for t in [t for t in R if t['name'] == walk]:
            tries = []
            for q in t.pop('tries', []):
                x, z, yaw, _ = q['view']
                d = np.hypot(p[:, 0]-x, p[:, 1]-z)
                turn = np.abs((np.arctan2(x-p[:, 0], z-p[:, 1])-yaw+np.pi) % (2*np.pi)-np.pi)
                if d.min() > 2.2 and done < most and len(ways.query(sh.Point(x, z), 'dwithin', 1.5)):
                    tries.append(dict(q, score=q['score']+.7*float((w*np.exp(-d/12))[(turn < CONE) & (d < FAR)].sum())))
            best = views.sight(t, sorted(tries, key=lambda q: -q['score']), -4)
            if best and all(math.hypot(best['view'][0]-v['view'][0], best['view'][1]-v['view'][1]) > 12 for v in V):
                done += 1
                V.append({**t, **best, 'id': f'{len(V)+1:02}'})
        print(walk, done, 'places', flush=True)
    return V


def air(v, N, px, size=27.):
    sys.path.insert(0, SET['air'])
    import photo
    x, z, yaw, _ = v['view']
    u, r = np.array([-math.sin(yaw), -math.cos(yaw)]), np.array([math.cos(yaw), -math.sin(yaw)])
    c = np.array([x, z])+u*size*.43
    big = size*1.45
    im = photo.view(*c, big, round(px*1.45), plain=True).rotate(-math.degrees(yaw), Image.BICUBIC)
    e = (im.width-px)//2
    im = im.crop((e, e, e+px, e+px))
    d, k, font = ImageDraw.Draw(im), px/size, ImageFont.truetype('arial.ttf', 15)
    at = lambda q: (px/2+float((np.array(q)-c)@r)*k, px/2-float((np.array(q)-c)@u)*k)
    for n in N:
        ink = dict(add='yellow', move='#40b0ff', hide='red')[n['what']]
        a, b = at((n['x'], n['z']))
        if 0 < a < px and 0 < b < px:
            q = .55*k
            d.ellipse((a-q, b-q, a+q, b+q), outline=ink, width=2)
            d.text((a+q, b-q-8), n['id'], ink, font, stroke_width=2, stroke_fill='black')
    a, b = at((x, z))
    d.polygon([(a, b-22), (a-10, b+6), (a+10, b+6)], 'yellow', 'black')
    return im


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('public'), a.add_argument('over', type=Path), a.add_argument('out', type=Path)
    a.add_argument('--again', nargs='*', metavar='NN')
    a = a.parse_args()
    work = a.out/'work'
    work.mkdir(parents=True, exist_ok=True)
    N = [n for n in json.loads((a.over.parent/'things25.json').read_text(encoding='utf8'))['placed']]
    f = a.out/'places.json'
    if a.again is not None:
        V = [v for v in json.loads(f.read_text(encoding='utf8')) if not a.again or v['id'] in a.again]
    else:
        V = places(N, work, 3)
        f.write_text(json.dumps(V, indent=1), encoding='utf8')
    print(len(V), 'places', flush=True)
    os.environ.setdefault('LIMIT', '400')
    run = run_folder(a.public, a.over, work)
    pictures.shoot('before', V, work/'live')
    for v in V:
        (work/'new'/'day'/f"{v['id']}.jpg").unlink(missing_ok=True)
    pictures.shoot(run, V, work/'new')
    shutil.rmtree(run)
    font, small, w, h = ImageFont.truetype('arial.ttf', 24), ImageFont.truetype('arial.ttf', 17), 960, 600
    for v in V:
        A = [Image.open(work/n/'day'/f"{v['id']}.jpg").convert('RGB').resize((w, h), Image.LANCZOS) for n in ('live', 'new')]+[air(v, N, h)]
        s = Image.new('RGB', (sum(p.width for p in A)+12, h+38), 'white')
        d, x = ImageDraw.Draw(s), 0
        d.text((8, 5), f"{v['id']}  {v['name']}  x {v['view'][0]:.0f}  z {v['view'][1]:.0f}", 'black', font)
        for p, name in zip(A, ('live', 'new', 'air photo 2025, the view goes up')):
            s.paste(p, (x, 38))
            d.rectangle((x+8, 46, x+20+d.textlength(name, font), 76), 'black')
            d.text((x+14, 47), name, 'white', font)
            x += p.width+6
        s.save(a.out/f"{v['id']}.jpg", quality=88)
    print('sheets in', a.out)


if __name__ == '__main__':
    main()
