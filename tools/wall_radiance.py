"""Linear radiance for offline wall reflection rays in Three.js world space.

The second dimension of the output is always sun, gold, night. There is no
exposure, display transform or sRGB transfer on the stored reflection maps.
"""

from functools import cache
import gzip
import json
from pathlib import Path

import numpy as np


_ROOT = Path(__file__).resolve().parents[1] / "public" / "finishes"
_GI = json.loads((_ROOT / "field/index.json").read_bytes())["gi"]
_TIMES = ("sun", "gold", "night")
_AZ, _EL = np.deg2rad([_GI["lights"][k] for k in _TIMES]).T
_DIR = np.stack((np.cos(_AZ) * np.cos(_EL), np.sin(_EL),
                 np.sin(_AZ) * np.cos(_EL)), axis=1).astype(np.float32)
SUN_DIRS = _DIR[:2].copy()  # Build shadow rays from hit towards the sun.
_PI = np.pi
_BACKGROUND = (.69, .59, .048)


def _f(x):
    return np.asarray(x, dtype=np.float32)


def _smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def _encode(rgb):
    """Companion to the HDR decoder in src/reflection-maps.js."""
    return np.rint(255 * np.sqrt(rgb / (1 + rgb))).astype(np.uint8)


def _sample(image, x, y, wrap=False):
    """Bilinear in pixel coordinates, with texel centres on integers."""
    h, w = image.shape[:2]
    x = x % w if wrap else np.clip(x, 0, w - 1)
    y = np.clip(y, 0, h - 1)
    i, j = x.astype(np.int32), y.astype(np.int32)
    u, v = (x - _f(i))[:, None], (y - _f(j))[:, None]
    l, r = i % w, (i + 1) % w if wrap else np.minimum(i + 1, w - 1)
    k = np.minimum(j + 1, h - 1)
    a = image[j, l] * (1 - u) + image[j, r] * u
    b = image[k, l] * (1 - u) + image[k, r] * u
    return a * (1 - v) + b * v


def _twilight(w=1536):
    """Same seeded noise, high cloud projection and west glow as night-sky.js."""
    h = w // 2
    az = ((_f(np.arange(w)) + .5) / w - .5) * (2 * _PI)
    alt = (.5 - (_f(np.arange(h))[:, None] + .5) / h) * _PI
    dx, dz = np.cos(az), np.sin(az)
    s = np.maximum(0, np.sin(alt))
    table = np.empty(65536, np.float32)
    seed = 20260715
    for i in range(len(table)):
        seed = (seed * 1664525 + 1013904223) & 0xffffffff
        table[i] = seed / 4294967296

    def noise(x, y):
        i, j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
        u, v = _smooth(x - _f(i), 0, 1), _smooth(y - _f(j), 0, 1)
        a, b = (j & 255) * 256, ((j + 1) & 255) * 256
        l, r = i & 255, (i + 1) & 255
        return ((1 - v) * ((1 - u) * table[a + l] + u * table[a + r])
                + v * ((1 - u) * table[b + l] + u * table[b + r]))

    above = slice(0, h // 2)
    radius = 1.75 * np.cos(alt[above]) / (.084 + s[above])
    x, y = radius * dx + 2, radius * dz * 2.25 + 47
    cover = sum(weight * noise(x * f, y * f) for f, weight in
                ((1, .5), (2.15, .25), (4.4, .14), (9, .07), (19, .04)))
    cloud = np.zeros((h, w), np.float32)
    cloud[above] = _smooth(cover, .5, .765) * _smooth(s[above], 0, .14)
    trans = 1 - .58 * cloud
    horizon, low = np.exp(-4.6 * s), np.exp(-12 * s)
    ember = low * np.maximum(0, dx) ** 5
    rgb = np.stack((
        (.035 + .34*horizon + .27*low + 1.52*ember)*trans + cloud*(.18 + .26*ember),
        (.103 + .63*horizon + .20*low + .40*ember)*trans + cloud*.215,
        (.336 + 1.08*horizon + .39*np.exp(-(s - .17)**2/.048))*trans + cloud*.29,
    ), axis=-1)
    ground = _smooth(-alt, .003, .13)[..., None]
    return rgb * (1 - ground) + _f([.081, .075, .073]) * ground


@cache
def _panorama(t):
    """Reconstruct the runtime linear HDR panorama before background gain."""
    if t == 2:
        return _twilight(), .5
    key = _TIMES[t]
    meta = json.loads((_ROOT / (key + ".json")).read_bytes())
    w, h, u, v = (meta[k] for k in ("w", "h", "u", "v"))
    data = gzip.decompress((_ROOT / (key + ".bin")).read_bytes())
    src = np.frombuffer(data, np.uint8).reshape(h, w, 4)
    gain = _f(np.exp2(np.arange(256) - 128.) / (255 * meta["median"]))
    rows = np.arange(h)
    a = _PI * (.5 - (rows + .5) / h)
    ratio = np.tan(_PI * (.5 - v)) / np.tan(_EL[t])
    sy = np.where(a <= 0, rows, (.5 - np.arctan(np.tan(a)*ratio)/_PI)*h - .5)
    sy = np.clip(sy, 0, h-1)
    j = sy.astype(np.int32)
    frac = _f(sy - j)[:, None, None]
    blend = _f(_smooth(rows/h, .495, .57))[:, None, None]
    dusk = (1 - _f(_smooth(a, .04, .68))[:, None, None]) * (1 - blend) * t
    rgb = np.empty((h, w, 3), np.float32)
    for start in range(0, h, 64):
        block = slice(start, start + 64)
        left, right = src[j[block]], src[np.minimum(j[block] + 1, h - 1)]
        linear = (left[..., :3] * gain[left[..., 3:]] * (1 - frac[block])
                  + right[..., :3] * gain[right[..., 3:]] * frac[block])
        linear *= 1 - blend[block]
        linear /= 1 + np.maximum(0, linear[..., 1:2] - .9) * (.50 if t else .18)
        linear *= 1 + _f([.34, -.37, -.74]) * dusk[block]
        rgb[block] = np.minimum(22, linear + _f([.18, .195, .145])*blend[block])
    if t == 1:
        cx, cy = w*u - .5, h*(.5 - _EL[t]/_PI) - .5
        x, y = np.arange(-24, 25) + int(cx), np.arange(-24, 25) + int(cy)
        d = np.hypot((x-cx)*2*_PI/w*np.cos(_EL[t]), (y[:, None]-cy)*_PI/h)
        r, edge = np.deg2rad(.265), .55*_PI/h
        flux = 18*(1 - _smooth(d, r-edge, r+edge)) + 1.5*np.exp(-d/.012)
        rgb[y[:, None], x % w] += _f(flux)[..., None] * _f([1, .43, .135])
    return rgb, u


def make_skies(directions):
    """Sample all three skies along N world-space unit ray directions."""
    d = _f(directions)
    out = np.empty((len(d), 3, 3), np.uint8)
    if not len(d):
        return out
    az = np.arctan2(d[:, 2], d[:, 0])
    v = .5 - np.arcsin(np.clip(d[:, 1], -1, 1)) / _PI
    for t in range(3):
        image, u = _panorama(t)
        h, w = image.shape[:2]
        x = (u + (az - float(_AZ[t])) / (2*_PI))*w - .5
        out[:, t] = _encode(_sample(image, x, v*h - .5, True) * _BACKGROUND[t])
    return out


@cache
def _field():
    """Unpack the two hemispheres of the campus four-bounce probe field."""
    h, w = _GI["height"], _GI["width"]
    th, tw = h // 4, w // 4
    # Sky visibility and terrain height are shared by all three times.
    field = np.empty((h, w, 20), np.uint8)
    for k in range(16):
        x, y = (k % 4)*tw, (k // 4)*th
        dst = field[y:y+th, x:x+tw]
        for t, key in enumerate(_TIMES):
            data = gzip.decompress((_ROOT / "field" / f"{key}-g{k}.bin").read_bytes())
            packed = np.frombuffer(data, np.uint8).reshape(4, -1)
            planes = np.cumsum(packed, axis=1, dtype=np.uint8).reshape(4, 2, th+2, tw+2)
            tile = planes[:, :, 1:-1, 1:-1].transpose(2, 3, 1, 0)
            if t == 0:
                dst[..., :2] = tile[..., 3]
            dst[..., 2+6*t:8+6*t] = tile[..., :3].reshape(th, tw, 6)
    return field


def _probes(p, n, up):
    offset = (1 - np.abs(n[:, 1])) * 1.5
    x = (p[:, 0] + n[:, 0]*offset - _GI["origin"][0]) / _GI["step"]
    y = (p[:, 2] + n[:, 2]*offset - _GI["origin"][1]) / _GI["stepZ"]
    samples = _sample(_field(), x - .5, y - .5) / 255
    x, y = x / _GI["width"], y / _GI["height"]
    edge = np.minimum(np.minimum(x, 1-x), np.minimum(y, 1-y))
    reach = 1 - _smooth(p[:, 1] - (samples[:, 1]*127.5 - 8), 2, 17)
    reach *= _smooth(edge, 0, .005)
    access = 1 - .84 * reach * (1 - samples[:, 0])
    upper, lower = np.moveaxis(samples[:, 2:].reshape(-1, 3, 2, 3), 2, 0)
    light = (upper**2 * up + lower**2 * (1-up)) * (.5*reach[:, None, None])
    return access[:, None, None], light


_SRGB = np.arange(256, dtype=np.float32) / 255
_LINEAR = np.where(_SRGB <= .04045, _SRGB/12.92, ((_SRGB + .055)/1.055)**2.4)
_KEY = _f([_LINEAR[[255, 227, 186]], [1, .361, .104], [.38, .60, 1]])
_ENERGY = _KEY * (_f([6.6, 7.6, .145])[:, None] / _PI)
_BOUNCE = _ENERGY * _f([1, 1, _GI["nightRange"]])[:, None]


@cache
def _ambient():
    """Approximate diffuse PMREM with cosine-weighted sky/ground averages."""
    fill = _LINEAR[np.array([[[177,215,255], [244,205,162]],
                             [[177,215,255], [244,205,162]],
                             [[162,197,255], [141,129,118]]])]
    fill *= (_f([.42, .425, .09]) / _PI)[:, None, None]
    for t, strength in enumerate((.265, .16, .057)):
        image, _ = _panorama(t)
        alt = (.5 - (np.arange(len(image)) + .5)/len(image)) * _PI
        weights = np.sin(alt) * np.cos(alt)
        rows = image.mean(axis=1)
        for side, sign in enumerate((1, -1)):
            fill[t, side] += strength * np.average(rows, axis=0, weights=np.maximum(0, sign*weights))
    return fill[:, 0], fill[:, 1]


def _windows(p, n):
    # Recessed warm/cool bays, locked to the wall like src/glazing.js.
    along = (n[:, 2]*p[:, 0] - n[:, 0]*p[:, 2]) / np.maximum(1e-6, np.hypot(n[:, 2], n[:, 0]))
    bay = (.5 + .5*np.cos(.78*along + .37*p[:, 1] + .46*np.sin(.35*along)))[:, None]
    tint = _f([1, .54, .255]) + _f([-.15, .27, .465])*bay
    vertical = (1 - _smooth(np.abs(n[:, 1]), .18, .68))[:, None]
    return _f([.044, .032, .020])*(1-vertical) + vertical*tint*(.064 + .037*bay)


def shade(points, normals, tints, visible):
    """Shade N ray hits. Tint bytes are sRGB plus tag 0/1/2 (solid/glass/leaf).

    visible[:, :2] is the first-hit visibility of the sun and evening sun.
    At night the directional light is a broad sky key, masked by probe access.
    """
    p, n = _f(points), _f(normals)
    if not len(p):
        return np.empty((0, 3, 3), np.uint8)
    tints = np.asarray(tints, dtype=np.uint8)
    diffuse = _LINEAR[tints[:, :3]]
    up = n[:, 1, None, None]*.5 + .5
    access, light = _probes(p, n, up)
    top, bottom = _ambient()
    light *= _BOUNCE
    light += (top*up + bottom*(1-up)) * access
    cosine = np.einsum("ij,kj->ik", n, _DIR)
    cosine[:, :2] *= np.asarray(visible, dtype=bool)
    cosine[:, 2] *= access[:, 0, 0]
    light += np.maximum(0, cosine)[..., None] * _ENERGY
    light *= diffuse[:, None, :]
    leaves = tints[:, 3] == 2
    if np.any(leaves):
        albedo = diffuse[leaves]
        density = .77 + .37*_smooth(albedo[:, 1:2], .02, .28)
        through = np.minimum(_f([.19, .32, .11]), albedo*_f([.63, .72, .37])*density)
        back = np.maximum(0, -cosine[leaves])
        light[leaves] += .82*through[:, None, :]*back[..., None]*_ENERGY
    panes = tints[:, 3] == 1
    if np.any(panes):
        glow = _windows(p[panes], n[panes])
        light[panes, 1] += .25*glow
        light[panes, 2] += glow
    return _encode(light)
