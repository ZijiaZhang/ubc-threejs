"""Look at the baked light of a room without the browser.

python -B tools/campus/room_view.py <folder with index.json> <out.png> "<u v turn pitch [floor]>" ...
  --light sun|gold|night|lamps   lamps shows only these, the others add them as the page does
  --clay                         grey surfaces, to judge the light alone
  --wide 960  --small            pages for phones
python -B tools/campus/room_view.py <folder> <out.png> --page 3 [--light lamps]

Reads the finished package, so it also proves that the files fit together. What
is seen through the windows and the sun itself are left out. u runs along the
building, v to its north. turn: 0 looks to +v, 90 to -u, 180 to -v, 270 to +u.
"""
import argparse
import gzip
import json
from pathlib import Path

import numpy as np
from PIL import Image

import room_light as rl
import room_trace as rt

KEYS = 'sun', 'gold', 'night'
SUN = np.array([[1, .768, .491], [1, .361, .104], [.38, .60, 1.]])*[[6.6], [7.6], [.145]]/np.pi
# Surroundings and fill of src/light.js together, as transport.py has them
SKY = np.array([[.324, .356, .399], [.220, .252, .295], [.023, .042, .086]])
# src/rooms.js: strength of the lamps against the light of the day, their colour
LAMPS = {'sun': 800/(.5*np.pi*.828*17000), 'gold': 800/(.5*np.pi*.828*7400), 'night': 1.44, 'lamps': 1.44}
WARM = np.array([1, .8, .6])


def linear(c):
    return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)


class Package:
    def __init__(self, folder, small=False):
        folder = Path(folder)
        self.meta = json.loads((folder/'index.json').read_text(encoding='utf8'))
        read = lambda name: gzip.decompress((folder/name).read_bytes())
        at, corner, normal, color, lens = 0, [], [], [], []
        self.uv, self.page, self.gain, self.light, self.lamp = [], [], [], [], []
        tri = []
        for m in self.meta['meshes']:
            if m['name'] == 'Glazing':
                continue
            raw, n, t = np.frombuffer(read(m['file']), 'u1'), m['vertices'], 3*m['triangles']
            place = [0]

            def take(k):
                place[0] += k
                return raw[place[0]-k:place[0]]

            def run(k):
                q = take(3*k).reshape(3, k).astype('i4')
                return np.cumsum(((q[0] | q[1] << 8 | q[2] << 16) << 8) >> 8)
            corner.append(np.stack([run(n) for _ in range(3)], 1)/self.meta['units'])
            normal.append(take(3*n).reshape(3, n).T.astype('i1')/127)
            color.append(np.array(m['palette'])[take(n), :3]/255)
            if m.get('paged'):
                self.page.append(take(n).astype(int))
                self.gain.append(take(4*n).reshape(4, n).T.astype(int))
                self.uv.append(np.stack((run(n), run(n)), 1)/32)
                self.light.append(np.zeros((n, 12)))
                self.lamp.append(np.zeros(n))
            else:
                self.lamp.append((take(n)/255.)**2)
                sky = [np.frombuffer(read(m['light'][k]), 'u1') for k in KEYS[:3]]
                assert all(q[:4].tobytes() == b'VGI3' and len(q) == 44+4*n for q in sky)
                self.light.append(np.concatenate([q[44:].reshape(n, 4) for q in sky], 1)/255.)
                self.page.append(np.full(n, -1))
                self.gain.append(np.zeros((n, 4), int))
                self.uv.append(np.zeros((n, 2)))
            tri.append(run(t).reshape(-1, 3)+at)
            assert place[0] == len(raw), m['name']+' has another size than expected'
            groups = np.concatenate([np.full(k//3, name == 'Lamp') for name, k in m['groups']])
            lens.append(groups)
            at += n
        for name in ('page', 'gain', 'uv', 'light', 'lamp'):
            setattr(self, name, np.concatenate(getattr(self, name)))
        self.corner, self.normal, self.color = map(np.concatenate, (corner, normal, color))
        self.tri, self.lens = np.concatenate(tri), np.concatenate(lens)
        pages = self.meta['pages']['small'] if small else self.meta['pages']
        self.size = pages['size']
        self.images = {k: np.stack(rl.unpack((folder/f).read_bytes())) for k, f in pages['files'].items()}

    def tracer(self):
        flat = np.zeros((len(self.tri), 4), 'u1')
        return rt.tracer(self.corner.astype('f4'), self.tri, flat, rl.axes(self.meta['walk'])[0])

    def sample(self, key, layer, page, uv):
        """Bilinear, like the graphics card, with the codes still in place."""
        q, n = self.images[key], self.size
        x, y = uv[:, 0]*n/rl.PAGE-.5, uv[:, 1]*n/rl.PAGE-.5
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        s, t = (x-i)[:, None], (y-j)[:, None]
        at = lambda a, b: q[2*page+layer, np.clip(b, 0, n-1), np.clip(a, 0, n-1)]/255.
        return (at(i, j)*(1-s)+at(i+1, j)*s)*(1-t)+(at(i, j+1)*(1-s)+at(i+1, j+1)*s)*t

    def shade(self, face, w, key, clay=False):
        """Radiance of points on the room, w: weights of the three corners."""
        ids = self.tri[face]
        mix = lambda q: np.einsum('ij,ij...->i...', w, q[ids])
        albedo = np.full((len(face), 3), .55) if clay else linear(mix(self.color))
        paged = self.page[ids[:, 0]] >= 0
        day, sky, lamp = np.zeros((len(face), 3)), np.zeros((len(face), 1)), np.zeros((len(face), 3))
        k = KEYS.index(key) if key in KEYS else 0
        light = mix(self.light[:, 4*k:4*k+4]**[4, 4, 4, 2])
        day, sky, lamp = light[:, :3], light[:, 3:], np.repeat(mix(self.lamp)[:, None], 3, 1)
        p = np.flatnonzero(paged)
        uv, page, gain = mix(self.uv)[p], self.page[ids[p, 0]], self.gain[ids[p, 0]]
        day[p] = self.sample(KEYS[k], 0, page, uv)**2*2.**((gain[:, k:k+1]-255)/rl.SHIFT)
        sky[p] = self.sample(KEYS[k], 1, page, uv)[:, 1:2]**2
        lamp[p] = self.sample('lamps', 0, page, uv)**2*2.**((gain[:, 3:]-255)/rl.SHIFT)
        out = albedo*lamp*WARM*LAMPS[key]
        if key in KEYS:
            out += albedo*(day*(.25*(16 if key == 'night' else 1))*SUN[k]+sky*SKY[k])
        out[self.lens[face]] = 8*np.median(out)
        return out


def picture(package, tracer, pose, key, wide=960, high=None, clay=False, shades=2):
    u, v, turn, pitch, *level = pose
    walk = package.meta['walk']
    high = high or wide*5//8
    aspect = wide/high
    fov = 72 if aspect < .9 else np.clip(np.degrees(2*np.arctan(1.58/aspect)), 48, 62)
    t = np.radians(turn)
    forward = np.array([-np.sin(t)*np.cos(pitch), np.cos(t)*np.cos(pitch), np.sin(pitch)])
    right = np.array([np.cos(t), np.sin(t), 0])
    up = np.cross(right, forward)
    n = shades
    y, x = np.mgrid[:high*n, :wide*n]
    s = np.tan(np.radians(fov)/2)
    d = forward+((x+.5)/(wide*n)*2-1)[..., None]*s*aspect*right-((y+.5)/(high*n)*2-1)[..., None]*s*up
    d = rl.place(walk, rl.unit(d.reshape(-1, 3)))
    eye = rl.place(walk, [u, v, (level[0] if level else 0)+1.65])
    _, face, w = tracer.hit(np.repeat(eye[None], len(d), 0), d)
    hit = face >= 0
    out = np.tile(SKY[KEYS.index(key) if key in KEYS else 2]*2, (len(d), 1))
    w = np.column_stack((w, 1-w.sum(1)))[hit]
    out[hit] = package.shade(face[hit], w, key, clay)
    return out.reshape(high, n, wide, n, 3).mean((1, 3)), hit.reshape(high, n, wide, n).mean((1, 3))


def develop(image, inside, balance=True):
    """Exposure for the middle of the room, a shoulder, and the eye's own white."""
    room = image[inside > .99]
    if balance:
        image = image/(room.mean(0)/room.mean())**.6
    grey = image @ rt.LUMA
    image = image*(.20/np.exp(np.log(grey[inside > .99]+1e-6).mean()))
    image = image*(1+image/9)/(1+image)*1.35
    image = np.clip(image, 0, 1)
    return np.rint(np.where(image <= .0031308, image*12.92, 1.055*image**(1/2.4)-.055)*255).astype('u1')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('poses', nargs='*')
    parser.add_argument('--light', default='sun')
    parser.add_argument('--clay', action='store_true')
    parser.add_argument('--small', action='store_true')
    parser.add_argument('--wide', type=int, default=960)
    parser.add_argument('--high', type=int)
    parser.add_argument('--page', type=int)
    args = parser.parse_args()
    package = Package(args.folder, args.small)
    if args.page is not None:
        pair = package.images[args.light][2*args.page:2*args.page+2]
        Image.fromarray(np.concatenate(list(pair), 1)).save(args.out)
        return
    tracer = package.tracer()
    lights = args.light.split(',')
    rows = [np.concatenate([develop(*picture(package, tracer, [float(q) for q in pose.split()], k, args.wide, args.high, args.clay)) for k in lights], 1)
            for pose in args.poses]
    Image.fromarray(np.concatenate(rows)).save(args.out)


if __name__ == '__main__':
    main()
