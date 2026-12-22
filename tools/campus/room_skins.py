"""The six textures all rooms share: softwood, concrete, paint, weave, veneer, wear.

python tools/campus/room_skins.py [preview.png]      writes public/rooms/skins.bin

Every tile is periodic, 512 px of RGBA8: R shade (128 neutral), G and B the slope
along and across the grain, A gloss (128 neutral, lighter is rougher). Concrete,
paint, veneer and the stains come from Poly Haven scans (CC0) that the Blender
project keeps in Textures. The rest is filtered noise. The last tile is not a
material but what years of use leave on all of them: R stains, G patches,
B scratches and scuffs (0 for none), A dust and clouds. src/room-skins.js scales
and tints them.
"""
import gzip
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

N = 512
OUT = Path(__file__).resolve().parents[2]/'public/rooms/skins.bin'
SCANS = Path(__file__).resolve().parents[3]/'ubc-blender/UBC_Campus/Textures'
rng = np.random.default_rng(12)
FX, FY = np.meshgrid(np.fft.fftfreq(N)*N, np.fft.fftfreq(N)*N)      # cycles per tile
y, x = np.mgrid[:N, :N]/N


def noise(shape):
    f = np.fft.fft2(rng.standard_normal((N, N)))*shape
    f[0, 0] = 0
    out = np.fft.ifft2(f).real
    return out/out.std()


def streaks(along, across):
    return noise(np.exp(-.5*((FX/along)**2+(FY/across)**2)))


def band(low, high):
    r = np.hypot(FX, FY)
    return noise(np.exp(-.5*(r/high)**2)-np.exp(-.5*(r/low)**2))


def tile(shade, height, size, rough, gain):
    """height in millimetres over a tile of size metres"""
    slope = [(np.roll(height, -1, k)-np.roll(height, 1, k))*.5*N/(size[1-k]*1000)*gain for k in (1, 0)]
    out = np.stack((shade/shade.mean()*.5, .5+slope[0], .5+slope[1], .5+rough-rough.mean()), -1)
    # Slopes and gloss need fewer steps than the shade. That halves the file.
    steps = np.array([4, 16, 16, 32])
    return np.clip(128+np.rint((np.clip(out, 0, 1)*255-128)/steps)*steps, 0, 255).astype('u1')


def softwood():         # 2 m along the grain, .4 m across
    warp = streaks(1.2, 2.2)*.9+streaks(3.5, 9)*.2
    phase = (y*72+warp+.9*np.sin(2*np.pi*(y+.13*np.sin(2*np.pi*x)))) % 1
    late = np.clip((phase-.42)/.5, 0, 1)**1.7*(1-np.clip((phase-.92)/.08, 0, 1))
    fibre, broad = streaks(5, 190), streaks(1.1, 5)
    fleck = np.clip(streaks(11, 150)-1.9, 0, 1.4)
    # Lines of growth vary in width and strength, as in real boards.
    late = late*np.clip(.62+.3*streaks(.8, 7), .15, 1.3)
    return tile(1-.30*late+.045*fibre+.06*broad-.16*fleck, .030*late+.012*fibre-.03*fleck, (2, .4), .05*fibre-.10*late, 3)


def scan(name, colour, normal, rough):
    """Shade relative to the mean, slopes, and gloss of a scan, as four planes."""
    read = lambda f: np.asarray(Image.open(SCANS/name/f).convert('RGB'), 'f4')/255
    c, n, r = read(colour), read(normal)*2-1, read(rough)[..., 0]
    shade = c.mean(2)
    up = np.maximum(n[..., 2], .3)
    return np.stack((shade/shade.mean()-1, -n[..., 0]/up, n[..., 1]/up, r-r.mean()), -1)


def scatter(planes, sites, size, count):
    """A periodic tile from feathered patches of the clean parts of a scan.
    Dividing by the root of the squared weights keeps the contrast."""
    total, weight = np.zeros((N, N, 4)), np.zeros((N, N, 1))
    ramp = np.clip(np.minimum(np.arange(size), np.arange(size)[::-1])/(size*.22), 0, 1)
    mask = (np.outer(ramp, ramp)**1.5)[..., None]+1e-4
    grid = int(np.ceil(count**.5))
    for k in range(grid*grid):
        x0, y0, x1, y1 = sites[k % len(sites)]
        px, py = rng.integers(x0, max(x0+1, x1-size)), rng.integers(y0, max(y0+1, y1-size))
        patch = planes[py:py+size, px:px+size]
        patch = patch-patch.mean((0, 1))
        at = (np.array([k // grid, k % grid])*N/grid+rng.uniform(-.2, .2, 2)*N/grid).astype(int)
        rows, cols = (at[0]+np.arange(size)) % N, (at[1]+np.arange(size)) % N
        total[np.ix_(rows, cols)] += patch*mask
        weight[np.ix_(rows, cols)] += mask**2
    return total/np.sqrt(weight)


def pack(planes, slope=1., steps=(4, 16, 16, 32), contrast=1.):
    shade, along, across, gloss = np.moveaxis(planes, -1, 0)
    out = np.stack((.5+contrast*.5*shade, .5+along*slope, .5+across*slope, .5+gloss), -1)
    steps = np.array(steps)
    return np.clip(128+np.rint((np.clip(out, 0, 1)*255-128)/steps)*steps, 0, 255).astype('u1')


def concrete():         # .68 m of Concrete Wall 008 between its form ties
    planes = scan('Garden/concrete_wall_008', 'Diffuse.jpg', 'nor_gl.jpg', 'Rough.jpg')
    return pack(scatter(planes, ((820, 60, 1040, 560), (562, 75, 785, 430), (622, 1155, 822, 1440), (832, 1150, 1040, 1345)), 190, 36), 1.6)


def paint():            # .4 m of the painted block of Concrete Wall 004
    planes = scan('Architecture/Barber', *(f'concrete_wall_004_{k}_2k.jpg' for k in ('diff', 'nor_gl', 'rough')))
    return pack(scatter(planes, ((560, 270, 1090, 730), (560, 790, 1090, 1230), (0, 790, 500, 1230)), 210, 25), 1.6, (4, 32, 32, 64), 1.5)


def veneer():           # .6 m of Fine Grained Wood, its fibres turned along the first axis
    planes = scan('Garden/fine_grained_wood', 'Diffuse.jpg', 'nor_gl.jpg', 'Rough.jpg').transpose(1, 0, 2)[..., [0, 2, 1, 3]]
    small = planes.reshape(N, 4, N, 4, 4).mean((1, 3))
    soft = np.fft.ifft2(np.fft.fft2(small[..., 0])*np.exp(-.5*(np.hypot(FX, FY)/2)**2)).real
    small[..., 0] = np.tanh((small[..., 0]-soft*.7)*1.1)
    small[..., 1:3] -= small[..., 1:3].mean((0, 1))
    return pack(small, 1.4)


def wear():             # about five metres
    planes = scan('Garden/concrete_wall_007', 'Diffuse.jpg', 'nor_gl.jpg', 'Rough.jpg').reshape(N, 4, N, 4, 4).mean((1, 3))

    def clean(plane):   # without the lines of the form boards
        f = np.fft.fft2(plane)
        f[(abs(FX) <= 3) & (abs(FY) >= 5)] = 0
        out = np.fft.ifft2(f).real
        return out/out.std()
    stain, patch = clean(planes[..., 0]), clean(planes[..., 3])
    # Scrapes of chair legs in shallow arcs, and short scuffs of heels
    big = 4*N
    sheet = Image.new('L', (big, big))
    draw = ImageDraw.Draw(sheet)
    for k in range(260):
        x, y, a = *rng.uniform(0, big, 2), rng.uniform(0, 2*np.pi)
        scuff = k % 3 == 0
        length, bend = (rng.uniform(20, 90), rng.normal(0, .4)) if scuff else (rng.uniform(80, 700)*rng.random(), rng.normal(0, .5))
        shade, width = int(rng.uniform(40, 190)), int(rng.integers(5, 12) if scuff else rng.integers(1, 4))
        points = []
        for t in np.linspace(0, 1, 14):
            points.append((x+length*t*np.cos(a+bend*t), y+length*t*np.sin(a+bend*t)))
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                draw.line([(p+i*big, q+j*big) for p, q in points], fill=shade, width=width)
    sheet = sheet.filter(ImageFilter.GaussianBlur(1.6)).resize((N, N), Image.BOX)
    scratch = np.asarray(sheet, 'f4')/255*np.clip(.75+.35*band(2, 9), .1, 1.4)
    f = np.hypot(FX, FY)
    cloud = noise(np.where(f > .5, np.maximum(f, 1)**-1.55, 0))
    out = np.stack((.5+.16*np.tanh(stain/1.6)*1.6, .5+.16*np.tanh(patch/1.6)*1.6, scratch, .5+.17*cloud), -1)
    return (np.rint(np.clip(out, 0, 1)*255/8)*8).clip(0, 255).astype('u1')


def weave():            # 96 mm, 48 threads each way
    u, v = x*48, y*48
    over = (np.floor(u)+np.floor(v)) % 2 > 0
    lift = lambda a, b: np.sin(np.pi*(a % 1))**.6*(.55+.45*np.cos(np.pi*(b % 1-.5)))
    height, yarn = np.where(over, lift(u, v), lift(v, u)), band(60, 200)
    thread = rng.normal(size=(2, 48))
    melange = np.where(over, thread[0][np.floor(u).astype(int)], thread[1][np.floor(v).astype(int)])
    return tile(.55+.5*height+.05*melange+.06*yarn+.03*band(1.5, 8), .35*height+.02*yarn, (.096, .096), .04*yarn, .35)


if __name__ == '__main__':
    tiles = np.stack([softwood(), concrete(), paint(), weave(), veneer(), wear()])
    # Channel by channel, so that similar bytes stay together.
    OUT.write_bytes(gzip.compress(tiles.transpose(0, 3, 1, 2).tobytes(), 9, mtime=0))
    print(OUT.name, tiles.shape, OUT.stat().st_size, 'bytes, mean', tiles.reshape(len(tiles), -1, 4).mean(1).round(1).tolist())
    if len(sys.argv) > 1:       # shade twice across, then slope and gloss
        rows = [np.hstack([np.tile(t[..., 0], (1, 2)), t[..., 1], t[..., 2], t[..., 3]]) for t in tiles]
        Image.fromarray(np.vstack(rows)).save(sys.argv[1])
