"""Pictures of small things without a browser: points on the triangles, nearest one wins. For the many sheets one looks
through while sorting; sheet.mjs draws the same with three.js."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from joins import cover

SUN = np.array([.45, .75, .5])/np.linalg.norm([.45, .75, .5])


def split(t, c, area=.4):
    """big triangles in four until they are small: cover() is coarse on large ones"""
    while True:
        x = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)
        b = x > area
        if not b.any():
            return t, c
        p, q, r = t[b].transpose(1, 0, 2)
        l, m, n = (p+q)/2, (q+r)/2, (r+p)/2
        t = np.concatenate([t[~b], np.stack([p, l, n], 1), np.stack([l, q, m], 1), np.stack([n, m, r], 1), np.stack([l, m, n], 1)])
        c = np.concatenate([c[~b]]+[c[b]]*4)


def picture(t, rgb, size=165, az=.55, tilt=.3, back=(207, 216, 223), post=True, more=2):
    """t (n,3,3), rgb 0..255 per triangle; a red post of 1 m stands beside it"""
    t = np.asarray(t, 'f8')
    q = t.reshape(-1, 3)
    lo, hi = q.min(0), q.max(0)
    f = np.array([np.sin(az)*np.cos(tilt), np.sin(tilt), np.cos(az)*np.cos(tilt)])
    r = np.array([np.cos(az), 0, -np.sin(az)])
    u = np.cross(f, r)
    P = q@np.stack([r, u], 1)
    a, b = P.min(0), P.max(0)
    S = size*more
    k = .94*S/max((b-a).max(), .05)
    n = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    c = (np.asarray(rgb)[:, :3]/255.)**2.2
    n = np.where((n@f)[:, None] < 0, -n, n)
    c = c*(np.array([.42, .47, .55])*(.65+.35*n[:, 1:2])+np.array([1.25, 1.15, 1.])*np.maximum(n@SUN, 0)[:, None])
    c = np.clip(c/(c+.6)*1.35, 0, 1)**(1/2.2)*255
    if post:
        x = lo[0]-.05*(hi-lo).max(), lo[1], (lo[2]+hi[2])/2
        w = .7/k
        d = np.array([[[0, 0, 0], [0, 1, 0], [0, 1, 0]], [[0, 0, 0], [0, 1, 0], [0, 0, 0]]], 'f8')
        d[0, 2] += r*w; d[1, 1] += r*w; d[1, 2] += r*w
        t, c = np.concatenate([t, d+x]), np.concatenate([c, [[200, 30, 30]]*2])
    t, c = split(t, c, max(.05, (size*2/k)**2/60))
    pts, i = cover(t, .8/k)
    p = pts@np.stack([r, u, f], 1)
    x = np.rint((p[:, 0]-(a[0]+b[0])/2)*k+S/2).astype(int)
    y = np.rint(S/2-(p[:, 1]-(a[1]+b[1])/2)*k).astype(int)
    m = (x >= 0) & (x < S) & (y >= 0) & (y < S)
    o = np.argsort(p[m, 2], kind='stable')
    im = np.empty((S, S, 3), 'f4')
    im[:] = back
    im[y[m][o], x[m][o]] = c[i[m][o]]
    return Image.fromarray(im.reshape(size, more, size, more, 3).mean((1, 3)).astype('u1'))


def sheet(cells, columns=16, size=165, text=3, title=None, font=None):
    """cells: [(picture, [lines])]"""
    f = ImageFont.truetype(font or 'C:/Windows/Fonts/segoeui.ttf', 11)
    h = 14*text+4
    top = 30 if title else 0
    rows = -(-len(cells)//columns)
    im = Image.new('RGB', (columns*(size+6), top+rows*(size+h+6)), 'white')
    d = ImageDraw.Draw(im)
    if title:
        d.text((6, 4), title, fill='black', font=ImageFont.truetype(font or 'C:/Windows/Fonts/segoeui.ttf', 18))
    for n, (p, lines) in enumerate(cells):
        x, y = n % columns*(size+6), top+n//columns*(size+h+6)
        im.paste(p, (x, y))
        for k, s in enumerate(lines[:text]):
            while d.textlength(s, font=f) > size:
                s = s[:-1]
            d.text((x+2, y+size+1+14*k), s, fill='black', font=f)
    return im
