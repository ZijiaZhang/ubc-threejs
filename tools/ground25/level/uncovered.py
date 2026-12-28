"""Surfaces that come to light although the light bake found them covered: they have neither sky nor bounce on their page and
are black in the shade.

    python uncovered.py check SITE LIGHT OVERLAY        looks every 25 cm at what lies on top before and after OVERLAY
    python uncovered.py keep SITE LIGHT OVERLAY         the same, and adds to `keep` in crossings.json the slabs that came to light
                                                        black, with the black ones beside them. Then build again
    [--box x0 z0 x1 z1] [--jobs 3] [--work FOLDER]

A picture that looks right proves nothing here: the page holds the light of the nearest 32 pages only, and a surface without its
page is lit like the ground around it. From another spot, or on a phone, the same slab is black.

LIGHT: the folder v2 of the repository with the baked light; several with ; between them."""
import argparse, collections, gzip, io, json, struct, tempfile, warnings
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image

import crossings as X
from layers import HOUSE, THING, Cast, Files, Shown, Site, Square, bary, codec, laid_lawn, shown_ground

SKY, BOUNCE = 5, 16                      # of 255: below both a surface was covered
CAME, SHARE, BESIDE = 3, .2, 2.5         # places 25 cm apart on a slab that came to light black; share of a slab beside it, metres
JOINTS = 0x544e494a
hx = lambda i: [i >> 16, (i >> 8) & 255, i & 255]


def begin(site, light, folder, over):
    global OLD, NEW, LIGHT, MESH, THIN
    warnings.filterwarnings('ignore', category=RuntimeWarning)
    s, NEW, LIGHT = Site(site), Site(f'{over}/public;{site}'), [Path(k) for k in light.split(';')]
    OLD = s, Files(s), Shown(folder), laid_lawn(s)
    MESH = {m[0]: m for m in json.loads(gzip.decompress(read('index.bin')))['meshes']}
    THIN = s.json('props/thinned.bin')['tiles']


def read(path):
    return next(k/path for k in LIGHT if (k/path).is_file()).read_bytes()


def own_light(raw):
    """name and number of the light coordinates of a tile that got new ones, see tools/campus/fewer/street.py"""
    n, m = struct.unpack_from('<II', raw)
    at = 8+19*n+n % 4+m*(2 if n < 65536 else 4)
    at += -at % 4
    if at+20 <= len(raw) and struct.unpack_from('<I', raw, at)[0] == JOINTS:
        name, files = struct.unpack_from('<II', raw, at+12)
        return (f'uv-{name:08x}-', files) if name else None


@lru_cache(300)
def charts(id, count):
    """place of every corner of a file in its light, triangles with corners of their own, corners the file has kept"""
    m = MESH.get(id)
    if not m:
        return None
    stem, files = id.startswith('props') and own_light(OLD[0].raw(id+'.bin')) or ('uv-', m[2])
    raw = gzip.decompress(b''.join(read(f'{m[1]}/{stem}{i}.bin') for i in range(files)))
    n, more, k, _ = struct.unpack_from('<4I', raw)
    b = np.frombuffer(raw, 'u1', 4*(n+more), 16).reshape(4, -1).cumsum(1, dtype='u1').astype('i4')
    uv = np.stack([b[0]+256*b[1], b[2]+256*b[3]], 1)/4
    uv[(b == 255).all(0)] = np.nan
    cut = {tuple(r[:3]): r[3:] for r in np.frombuffer(raw, '<u4', 6*k, 16+4*(n+2*more)).reshape(-1, 6).astype('i8').tolist()}
    stay, key = np.arange(n), id.split('/')[-1]
    if id.startswith('props') and key in THIN:
        t, gone, at = THIN[key], np.zeros(THIN[key][0], bool), 0
        for a, c in zip(t[1::2], t[2::2]):
            gone[at+a:at+a+c] = True
            at += a+c
        stay = np.flatnonzero(~gone)
        stay = stay[stay < n]
    if len(stay) != count:
        return None
    return uv, cut, stay


@lru_cache(24)
def page(id, k):
    m = MESH[id]
    r = next((r for r in m[4][1] if r[0] == k), None)
    if r is None:
        return None
    f, a = read(f'{m[1]}/pack-{r[1]}.bin'), r[2]
    sky, sun = (np.asarray(Image.open(io.BytesIO(d)).convert('RGB')) for d in (f[a:a+r[3]], f[a+r[3]:a+r[3]+r[4]]))
    return np.stack([sky[:, :, 0], sun.max(2)], 2)


def light(s, j, x, z):
    """sky and bounce at points on the faces j, -1 without a page"""
    out, w = np.full((len(j), 2), -1.), np.clip(bary(s.p[j], x, z), 0, 1)
    g = j < s.ng
    w[g] = np.einsum('nk,nkc->nc', w[g], s.w[j[g]])
    for k in np.unique(s.of[j][s.of[j] >= 0]):
        q = s.src[k]
        id = 'ground/cells/'+q['name'] if q['what'] == 'cell' else q['path'][:-4]
        r = charts(id, q['n'])
        if r is None:
            continue
        uv, cut, stay = r
        i = np.flatnonzero(s.of[j] == k)
        t = s.c[j[i]]-q['first']
        ok = (t >= 0).all(1) & (t < len(stay)).all(1)
        i, t = i[ok], stay[t[ok]]
        for a, c in enumerate(t.tolist()):
            for e in range(3):                                   # the same triangle may begin at another corner
                h = cut.get(tuple(c[e:]+c[:e]))
                if h:
                    t[a] = h[3-e:]+h[:3-e]
        p = np.einsum('nk,nkc->nc', w[i], uv[t])
        ok = np.isfinite(p).all(1)
        i, p = i[ok], p[ok]
        n = (p//640).astype(int)@(1, 16)
        for a in np.unique(n):
            v = page(id, int(a))
            if v is not None:
                e = n == a
                u = np.clip((p[e] % 640+1).astype(int), 0, 641)
                out[i[e]] = v[u[:, 1], u[:, 0]]
    return out


def one(q):
    x0, z0 = X.CORNER[0]+64*q[0], X.CORNER[1]+64*q[1]
    s = Square(*OLD, (x0-1, z0-1, x0+65, z0+65))
    if s.empty:
        return []
    for k in s.src:
        a, b = OLD[0].raw(k['path']), NEW.raw(k['path'])
        if a != b:
            read = codec.Cell if k['what'] == 'cell' else codec.Tile
            s.dy[k['first']:k['first']+k['n']] = read(b).xyz[:, 1].astype('f8')-read(a).xyz[:, 1]
    if not s.dy.any():
        return []
    x, z = (k.ravel() for k in np.meshgrid(x0+.125+.25*np.arange(256), z0+.125+.25*np.arange(256)))
    g, h = Cast(s.p[:s.ng]).first(x, z, np.full(len(x), 900.))
    x, z, h = x[g >= 0], z[g >= 0], h[g >= 0]
    f = np.flatnonzero(~s.fine)
    a, b = (Cast(p[f]).first(x, z, h+.45)[0] for p in (s.p, s.now(np.arange(len(s.p)))))
    m = (a >= 0) & (b >= 0)
    m[m] = s.piece[f[a[m]]] != s.piece[f[b[m]]]
    a, b, x, z = f[a[m]], f[b[m]], x[m], z[m]
    if not len(x):
        return []
    dark = [(v[:, 0] >= 0) & (v[:, 0] < SKY) & (v[:, 1] < BOUNCE) for v in (light(s, a, x, z), light(s, b, x, z))]
    def name(p):
        k = s.P['src'][p]
        box = s.P['box'][p]
        return (int(s.P['kind'][p]), 'ground') if k < 0 else (int(s.P['kind'][p]), s.src[k]['path'], round(float(box[0]+box[3])/2, 2),
                                                             round(float(box[2]+box[5])/2, 2), *hx(int(s.P['ink'][p])), round(float(s.P['area'][p]), 1))
    names = {p: name(p) for p in np.unique(s.piece[np.r_[a, b]]).tolist()}
    return [(float(u), float(v), names[i], names[j], bool(c), bool(d)) for u, v, i, j, c, d in zip(x, z, s.piece[a].tolist(), s.piece[b].tolist(), *dark)]


def dark_pieces(q):
    """slabs with their middle in this square that cross another surface and were covered in part"""
    x0, z0 = X.CORNER[0]+64*q[0], X.CORNER[1]+64*q[1]
    s = Square(*OLD, (x0-1, z0-1, x0+65, z0+65))
    if s.empty:
        return []
    R, P = s.crossings(x0, z0, X.SIDE, X.SIDE), s.P
    if not len(R):
        return []
    A = X.Apart(s, dict(X.HAND, keep=[]))
    out = []
    for u in np.unique(R[:, 3:5]):
        x, _, z = A.mid[u]
        if P['kind'][u] < THING or P['kind'][u] == THING+6 or A.sheet[u] or A.patch[u] or A.green[u] or A.cell[u] >= 900 or not .3 < P['area'][u] < 15:
            continue
        name = (str(A.path[u]), round(float(x), 2), round(float(z), 2), *hx(int(P['ink'][u])))
        if not (x0 <= x < x0+64 and z0 <= z < z0+64):
            continue
        F, _, x, z, _, _ = A.points([u], .15)
        v = light(s, F, x, z)
        k = float(((v[:, 0] >= 0) & (v[:, 0] < SKY) & (v[:, 1] < BOUNCE)).mean())
        if k > SHARE:
            out.append(name)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('what', choices=('keep', 'check')), p.add_argument('site'), p.add_argument('light'), p.add_argument('overlay')
    p.add_argument('--box', nargs=4, type=float), p.add_argument('--jobs', type=int, default=3), p.add_argument('--work')
    a = p.parse_args()
    L = X.squares(Site(a.site), a.box)
    with tempfile.TemporaryDirectory(dir=a.work) as t:
        shown_ground(Site(a.site), X.around(L), t)
        with Pool(a.jobs, begin, (a.site, a.light, t, a.overlay)) as pool:
            R = [k for r in pool.imap_unordered(one, L) for k in r]
            more = [k for r in pool.imap_unordered(dark_pieces, L) for k in r] if a.what == 'keep' else []
    dark = [k for k in R if k[5] and not k[4]]
    print(f'another surface on top: {len(R)/16:.0f} m2; now black, lit before: ground {sum(k[3][0] < THING for k in dark)/16:.0f} m2,',
          f'pieces {sum(k[3][0] >= THING for k in dark)/16:.0f} m2; black before, now lit {sum(k[4] and not k[5] for k in R)/16:.0f} m2')
    for k, c in collections.Counter(k[3] for k in dark if k[3][0] >= THING).most_common(40):
        print(f'  {c/16:.1f} m2 of {k[-1]}', *k[1:-1])
    if a.what == 'keep':
        by_hand = {(f"props/{h['piece'][0]}.bin", *h['piece'][1]) for h in X.HAND['lift']} | {(f"buildings/{f['uid']}.bin", *f['ink']) for f in X.HAND['floors']}
        count = collections.Counter(k[3] for k in dark if k[3][0] >= THING and k[3][0] != THING+6)
        came = [k[1:-1] for k, c in count.items() if c >= CAME and (k[-1] < 15 or c/16 > .1*k[-1])]
        beside = [k for k in more if any(k[0] == h[0] and np.hypot(k[1]-h[1], k[2]-h[2]) < BESIDE for h in came)]
        old = [tuple(k) for k in X.HAND['keep']]
        new = {k for k in came+beside if (k[0], *k[3:]) not in by_hand and not any(k[0] == h[0] and k[3:] == h[3:] and np.hypot(k[1]-h[1], k[2]-h[2]) < .06 for h in old)}
        path = X.HERE/'crossings.json'
        text = path.read_text(encoding='utf8')
        path.write_text(text[:text.index(' "keep"')]+' "keep": [\n'+',\n'.join('  '+json.dumps(k) for k in sorted(new | set(old)))+'\n ]\n}\n', encoding='utf8', newline='\n')
        print(f'keep: {len(old)} slabs and {len(new)} more')


if __name__ == '__main__':
    main()
