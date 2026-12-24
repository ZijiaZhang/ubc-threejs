"""Make the four skins of loose and built things on the shore.

    python skins.py <Blender project>/Textures <public/shore>

Rows: 0 weathered wood (.6 m across, 1.2 m along the grain, grain runs down),
1 bark (1.0 x 2.0 m, runs down), 2 stone and concrete (.9 m), 3 rust and
flaked paint (.8 m). Columns, all grey: slope across, slope down, brightness.
A WebP blurs colour, but not grey.

Scans, all CC0, polyhaven.com: fine_grained_wood (Rob Tuytel),
jolcham_oak_bark_01, gravel_concrete_02 (Dario Barresi, Charlotte Baglioni).
Cracks, chips and rust are computed.
"""
import sys, os
import numpy as np
from PIL import Image
src, out = sys.argv[1:3]
N = 1024
rng = np.random.default_rng(7)

def load(path, box=None, size=(N, N)):
    i = Image.open(os.path.join(src, path))
    if box: i = i.crop(box)
    return np.asarray(i.convert('RGB').resize(size, Image.LANCZOS), 'f4')/255

def spectrum(fx, fy, slope, seed):
    """Tileable noise, mean 0, deviation 1. fx, fy: waves per tile where it
    begins to fall off."""
    r = np.random.default_rng(seed).normal(size=(N, N))
    k = np.fft.fftfreq(N)*N
    d = np.hypot(k[None]/fx, k[:, None]/fy)
    a = np.fft.ifft2(np.fft.fft2(r)/(1+d*d)**(slope/2)).real
    return (a-a.mean())/a.std()

def gradient(h, across, down):
    """Slope of a height in metres."""
    return ((np.roll(h, -1, 1)-np.roll(h, 1, 1))*N/2/across, (np.roll(h, -1, 0)-np.roll(h, 1, 0))*N/2/down)

def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)

def slopes(normal, gain):
    n = normal*2-1
    z = np.maximum(n[..., 2], .25)
    # The scan has y up in the picture, the skin counts downwards.
    return -n[..., 0]/z*gain, n[..., 1]/z*gain

def level(b, soft=48):
    """Take out light and dark patches larger than a few centimetres."""
    k = np.fft.fftfreq(N)*N
    low = np.fft.ifft2(np.fft.fft2(np.log(b+.02))*np.exp(-(k[None]**2+k[:, None]**2)/soft**2)).real
    return np.exp(np.log(b+.02)-low*.8+low.mean()*.8)-.02

def cracks(count, seed, long, wide, wander):
    """Checks that open along the grain: dark, a few millimetres wide."""
    r = np.random.default_rng(seed)
    d = np.zeros((N, N), 'f4')
    for _ in range(count):
        x, y = r.uniform(0, N, 2)
        n = int(N*long*r.uniform(.25, 1)**1.5); w = wide*r.uniform(.35, 1)*N
        path = x+np.cumsum(np.convolve(r.normal(size=n+40), np.ones(41)/41, 'valid'))*wander
        t = np.linspace(0, 1, n)
        body = w*np.sin(np.pi*t**r.uniform(.5, 1.4))**.7
        for j in range(n):
            row, half = int(y+j) % N, body[j]
            span = np.arange(int(path[j]-half-2), int(path[j]+half+3))
            v = np.clip(1-np.abs(span-path[j])/(half+.7), 0, 1)
            col = span % N
            d[row, col] = np.maximum(d[row, col], v)
    return d

def wood():
    nor = load('Garden/fine_grained_wood/nor_gl.jpg'); col = load('Garden/fine_grained_wood/Diffuse.jpg').mean(2)
    gx, gy = slopes(nor, 1.3)
    # The long cracks of a trunk are drawn by the shader, they are longer than
    # this tile. Here are the short checks of 2 to 30 cm that lie between them.
    split = np.maximum(.8*cracks(70, 3, .24, .0021, .5), np.maximum(.55*cracks(520, 5, .13, .0009, .35), .32*cracks(1500, 6, .05, .0006, .25)))
    # Soft early wood wears away between the harder rings: fibres of 2 to 5 mm
    # that run on, split and end. No patches: seen from afar they would be drawn
    # out along the trunk like strokes of a brush.
    ridge = 1-smooth(.0, .75, np.abs(spectrum(46, 1.3, 2.7, 14)))
    ridge = ridge*(.35+.65*smooth(-.7, .9, spectrum(9, 1.6, 3, 11)))
    fine = spectrum(230, 4.5, 2.5, 15)
    h = .0012*ridge+.00017*fine-.0050*split
    ax, ay = gradient(h, .6, 1.2)
    b = level(col); b = b/b.mean()
    tone = (.80+.26*b)*(.84+.30*ridge)*(1+.055*fine)*(1-.74*smooth(.05, .7, split))
    return gx*.9+ax, gy*.5+ay, level(tone, 26)

def bark():
    p = 'Vegetation/Trees/jolcham_oak_bark_01/jolcham_oak_bark_01_'
    nor, col, dis = load(p+'nor_gl_2k.jpg'), load(p+'diff_2k.jpg'), load(p+'disp_2k.jpg').mean(2)
    gx, gy = slopes(nor, 1.5)
    # Old Douglas fir: deep furrows between corky plates.
    plate = np.abs(spectrum(7, 1.6, 3.4, 21)+.35*spectrum(22, 5, 3, 22))
    furrow = 1-smooth(.02, .42, plate)
    ax, ay = gradient(-.020*furrow, 1., 2.)
    b = level(np.minimum(col.mean(2), .42), 20); b = b/b.mean()
    high = (dis-dis.mean())/dis.std()
    return gx*.8+ax, gy*.8+ay, (.70+.32*b)*(1+.13*np.clip(high, -2, 2))*(1-.62*furrow)

def stone():
    nor, col = load('Garden/gravel_concrete_02/nor_gl.jpg', (0, 0, 877, 877)), load('Garden/gravel_concrete_02/Diffuse.jpg', (0, 0, 877, 877)).mean(2)
    # The piece of the scan is no tile of its own: fade it into itself.
    w = smooth(0, .14, np.minimum(np.linspace(0, 1, N), np.linspace(1, 0, N))); w = np.minimum(w[None], w[:, None])[..., None]
    mix = lambda a: a*w+np.roll(a, (N//2, N//2), (0, 1))*(1-w)
    gx, gy = slopes(mix(nor), 1.); b = level(mix(col[..., None])[..., 0]); b = b/b.mean()
    # Broken faces: sharp ridges between shallow shells of all sizes.
    chip = -np.abs(spectrum(6, 6, 3.4, 31))-.42*np.abs(spectrum(17, 17, 3.4, 32))-.18*np.abs(spectrum(44, 44, 3.4, 36))
    pit = smooth(1.9, 2.8, spectrum(120, 120, 4, 33))
    # Granite: pale feldspar and quartz, small black crystals.
    crystal = spectrum(170, 170, 3.2, 37)
    dark = smooth(1.15, 1.7, spectrum(150, 150, 3.4, 38)); pale = smooth(.9, 1.6, crystal)
    ax, ay = gradient(.0058*chip+.0022*spectrum(8, 8, 3.2, 34)-.0022*pit, .9, .9)
    return gx*.8+ax, gy*.8+ay, (.74+.28*b)*(1+.05*spectrum(14, 14, 3, 35))*(1-.40*pit)*(1-.34*dark)*(1+.13*pale)

def rust():
    patch = spectrum(6, 5, 2.9, 41); fine = spectrum(90, 90, 2.4, 42); blister = np.maximum(spectrum(46, 46, 4, 43)-.4, 0)
    flake = smooth(-.12, .12, patch+.35*spectrum(34, 34, 2.6, 44))
    ax, ay = gradient(.0011*flake+.0011*blister+.00022*fine, .8, .8)
    return ax, ay, (.45+.50*flake)*(1+.14*fine)*(1-.10*blister)

GAIN = [1.5, 1.5, 1.2, .7]
rows = []
for make, gain in zip((wood, bark, stone, rust), GAIN):
    x, y, b = make()
    b = b/b.mean()*.5
    print(make.__name__, 'slope', np.percentile(np.abs(x), [50, 95, 99.5]).round(2), np.percentile(np.abs(y), [50, 95, 99.5]).round(2), 'brightness', b.std().round(3))
    rows.append([np.clip(v, 0, 1) for v in (.5+.5*x/gain, .5+.5*y/gain, b)])
for size, quality, name in ((768, 20, 'skins.webp'), (N//2, 24, 'skins-512.webp')):
    tile = lambda a: np.asarray(Image.fromarray(a.astype('f4')).resize((size, size), Image.BOX if size == N//2 else Image.LANCZOS)).clip(0, 1)
    sheet = np.concatenate([np.concatenate([tile(c) for c in row], 1) for row in rows], 0)
    part = os.path.join(out, name+'.part')
    Image.fromarray(np.rint(sheet*255).astype('u1')).convert('RGB').save(part, 'webp', quality=quality, method=6)
    os.replace(part, os.path.join(out, name))
    print(name, sheet.shape, os.path.getsize(os.path.join(out, name)))
