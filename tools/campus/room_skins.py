"""The surface tiles all walk-in rooms share.

python tools/campus/room_skins.py [out folder] [preview.png]     default public/rooms

Eight periodic tiles of four planes: shade (128 neutral), slope along and across
the grain, and gloss (128 neutral, lighter is rougher). Three wide ones carry
what one sees from 2 to 6 m, five narrow ones what one sees close up:
  skins.webp       concrete 2.71 m, floor 3.4 m, wood (softwood 3.2 x .64 m in
                   the lower half, sliced veneer 2.4 x .6 m in the upper)
  skins-fine.webp  gypsum .5 m, cloth .16 m, carpet .5 m, wear 5.3 m, chips .5 m
Phones load skins-s.webp and skins-fine-s.webp, less than half as wide. The
wear tile is not a material but what years leave on all of them: stains, worn
patches, scratches (0 for none) and dust.

A file holds one grey picture per plane, four beside each other and a row per
tile, because WebP keeps only the brightness at full resolution. The scans are
from Poly Haven (CC0), kept in Textures of the Blender project. The rest is
computed. src/room-skins.js scales and tints all of it.
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

SCANS = Path(__file__).resolve().parents[3]/'ubc-blender/UBC_Campus/Textures'
if not SCANS.exists():      # a work copy inside the repository
    SCANS = Path('D:/UBC/ubc-blender/UBC_Campus/Textures')
WIDE, FINE = 1024, 512
PHONE = {WIDE: 448, FINE: 256}
rng = np.random.default_rng(12)


class Field:
    """Periodic noise on a tile of rows x cols pixels. Sizes in cycles per tile,
    x along the columns."""
    def __init__(self, rows, cols):
        self.shape = rows, cols
        self.fx, self.fy = np.meshgrid(np.fft.fftfreq(cols)*cols, np.fft.fftfreq(rows)*rows)
        self.y, self.x = np.mgrid[:rows, :cols]/np.array([rows, cols]).reshape(2, 1, 1)

    def shaped(self, weight):
        f = np.fft.fft2(rng.standard_normal(self.shape))*weight
        f[0, 0] = 0
        out = np.fft.ifft2(f).real
        return out/out.std()

    def streaks(self, along, across):
        return self.shaped(np.exp(-.5*((self.fx/along)**2+(self.fy/across)**2)))

    def band(self, low, high):
        r = np.hypot(self.fx, self.fy)
        return self.shaped(np.exp(-.5*(r/high)**2)-np.exp(-.5*(r/low)**2))

    def clouds(self, power, low=1, high=1e9):
        r = np.hypot(self.fx, self.fy)
        return self.shaped(np.where((r >= low) & (r <= high), np.maximum(r, 1)**-power, 0))


def unit(a, limit=3.5):
    a = a-a.mean()
    return np.clip(a/a.std(), -limit, limit)


def slopes(height, size):
    """height in metres over a tile of size metres (along, across)"""
    rows, cols = height.shape
    return ((np.roll(height, -1, 1)-np.roll(height, 1, 1))*.5*cols/size[0],
            (np.roll(height, -1, 0)-np.roll(height, 1, 0))*.5*rows/size[1])


def pack(shade, along, across, gloss, spread=.13, slope=.07, rough=.09):
    """Every plane uses the same share of its range. The rows of room-skins.js
    give the strength, so nothing is lost to rounding here."""
    level = np.hypot(along, across).std()+1e-9
    return np.stack((.5+unit(shade)*spread, .5+np.clip(along/level, -4, 4)*slope,
                     .5+np.clip(across/level, -4, 4)*slope, .5+unit(gloss)*rough), -1).clip(0, 1)


def scan(name, colour, normal, rough):
    """Shade relative to the mean, slopes, and gloss of a scan, as four planes.
    Upright: the first row is the lowest."""
    read = lambda f: np.asarray(Image.open(SCANS/name/f).convert('RGB'), 'f4')[::-1]/255
    c, n, r = read(colour), read(normal)*2-1, read(rough)[..., 0]
    shade, up = c.mean(2), np.maximum(n[..., 2], .3)
    return np.stack((shade/shade.mean()-1, -n[..., 0]/up, -n[..., 1]/up, r-r.mean()), -1)


def half(planes, times=2):
    n, m, c = planes.shape
    return planes.reshape(n//times, times, m//times, times, c).mean((1, 3))


def soft(a, sigma):
    return ndimage.gaussian_filter(a, sigma, mode='wrap')


def scatter(planes, n, sites, size, count):
    """A periodic tile from feathered patches of the clean parts of a scan.
    Dividing by the root of the squared weights keeps the contrast."""
    total, weight = np.zeros((n, n, 4)), np.zeros((n, n, 1))
    ramp = np.clip(np.minimum(np.arange(size), np.arange(size)[::-1])/(size*.22), 0, 1)
    mask = (np.outer(ramp, ramp)**1.5)[..., None]+1e-4
    grid = int(np.ceil(count**.5))
    for k in range(grid*grid):
        x0, y0, x1, y1 = sites[k % len(sites)]
        px, py = rng.integers(x0, max(x0+1, x1-size)), rng.integers(y0, max(y0+1, y1-size))
        patch = planes[py:py+size, px:px+size]
        patch = patch-patch.mean((0, 1))
        at = (np.array([k // grid, k % grid])*n/grid+rng.uniform(-.2, .2, 2)*n/grid).astype(int)
        rows, cols = (at[0]+np.arange(size)) % n, (at[1]+np.arange(size)) % n
        total[np.ix_(rows, cols)] += patch*mask
        weight[np.ix_(rows, cols)] += mask**2
    return total/np.sqrt(weight)


# Wide tiles --------------------------------------------------------------------
def concrete():
    """The whole Concrete Wall 008 with its pour marks and pores, but without the
    form lines and tie holes: the shader draws those by panel, where a wall is
    large enough to have them, and starts every panel at another place."""
    p = scan('Garden/concrete_wall_008', 'Diffuse.jpg', 'nor_gl.jpg', 'Rough.jpg')
    n = len(p)
    k = n/900               # places read off a picture of 900 pixels
    marks = np.zeros((n, n), 'f4')
    yy, xx = np.mgrid[:n, :n]
    row = lambda y: (900-y)*k
    for y in (25, 203, 310, 476, 640, 760):
        for x in (52, 202, 351, 502, 652, 803):
            marks[(xx-x*k)**2+(yy-row(y))**2 < (13*k)**2] = 1
    for x, y in ((446, 594), (447, 687)):
        marks[(xx-x*k)**2+(yy-row(y))**2 < (15*k)**2] = 1
    for x in (14, 239, 464, 689):
        marks[abs(xx-x*k) < 6.5*k] = 1
    for y in (260, 710):
        marks[abs(yy-row(y)) < 6*k] = 1
    # Fill from two places further on, level with the surroundings
    marks = soft(marks, 1.6*k)[..., None].clip(0, 1)
    marks = np.minimum(1, marks*1.7)
    rough = soft(p[..., 0], 14*k)
    for dy, dx in ((31, 47), (-37, 29)):
        other = np.roll(p, (int(dy*k), int(dx*k)), (0, 1))
        other[..., 0] += rough-soft(other[..., 0], 14*k)
        clean = 1-np.roll(marks, (int(dy*k), int(dx*k)), (0, 1))
        p = p*(1-marks*clean)+other*marks*clean
    p = half(p)
    f = Field(WIDE, WIDE)
    # The skin of the cement flakes off in patches and runs down with the water,
    # as on the columns of the Earth Sciences Building
    q = half(scan('Garden/concrete_wall_007', 'Diffuse.jpg', 'nor_gl.jpg', 'Rough.jpg'))
    g = np.fft.fft2(q[..., 0])
    g[(abs(f.fx) <= 3) & (abs(f.fy) >= 5)] = 0
    flakes = np.fft.ifft2(g).real
    flakes = np.tanh((soft(flakes, 1.2)-soft(flakes, 60))/.07)
    runs = f.streaks(26, 1.6)*.6+f.streaks(70, 2.6)*.4
    fields = np.tanh(f.clouds(1.5, 1, 30)*1.1)
    patches = np.tanh((f.clouds(1.25, 4, 220)+.8*runs-.6)*6)*.5+.5
    pores = np.tanh(p[..., 0]/p[..., 0].std()*.55)/.55
    shade = .62*pores+1.0*flakes+.30*runs+.4*fields-1.5*patches*(.65+.35*np.tanh(fields*2))
    gloss = p[..., 3]/p[..., 3].std()+.6*patches-.5*flakes
    return pack(shade, p[..., 1], p[..., 2], gloss)


def floor():
    """Polished concrete: clouds from the trowel, fines, a few hair cracks and a
    surface that is not quite level, which draws reflections long"""
    f = Field(WIDE, WIDE)
    warp = f.clouds(1.8, 1, 24)*22
    yy, xx = np.mgrid[:WIDE, :WIDE]
    bend = lambda a: ndimage.map_coordinates(a, (yy+warp, xx-np.roll(warp, 311, 0)), order=1, mode='grid-wrap')
    trowel = bend(f.streaks(7, 26))*.55+bend(f.streaks(24, 8))*.45
    clouds = np.tanh(f.clouds(1.45, 2, 90)*1.2)
    islands = np.tanh((f.clouds(1.3, 3, 60)-.5)*3)
    chips = scatter(scan('Garden/concrete_pavement_02', 'Diffuse.jpg', 'nor_gl.jpg', 'Rough.jpg'),
                    WIDE, CHIPS, 230, 64)[..., 0]
    size = 4*WIDE
    sheet = Image.new('L', (size, size))
    draw = ImageDraw.Draw(sheet)
    for k in range(4):
        x, y, a = *rng.uniform(0, size, 2), rng.uniform(0, 2*np.pi)
        path = [(x, y)]
        for _ in range(int(rng.integers(50, 130))):
            a += rng.normal(0, .16)
            x, y = x+26*np.cos(a), y+26*np.sin(a)
            path.append((x+rng.normal(0, 3), y+rng.normal(0, 3)))
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                draw.line([(p+i*size, q+j*size) for p, q in path], fill=int(rng.uniform(110, 230)), width=5)
    crack = np.asarray(sheet.resize((WIDE, WIDE), Image.BOX), 'f4')/255
    crack *= np.clip(.8+.5*f.band(3, 12), .15, 1.2)
    shade = .75*clouds+.42*islands+.38*trowel+.42*chips/chips.std()*(.8+.2*clouds)-5.5*crack
    height = f.clouds(2.6, 5, 40)*.00012-crack*.0002
    along, across = slopes(height, (3.4, 3.4))
    gloss = .8*np.roll(clouds, 97, 0)+.5*trowel+.35*f.band(60, 200)+5*crack+.4*islands
    return pack(shade, along, across, gloss)


def rings(phase):
    """Early wood darkens slowly into late wood, which ends sharply"""
    t = phase % 1
    return np.clip((t-.30)/.58, 0, 1)**1.8*(1-np.clip((t-.90)/.10, 0, 1))


def board(n, m, length, width, arches, pith, spacing, knots, noise):
    """One sawn board of n x m pixels, endless along its length"""
    x = np.arange(m)[None]/m*length
    t = (np.arange(n)[:, None]+.5)/n*width-pith
    phase = np.sqrt(t*t+(.55*spacing+.006)**2)/spacing+arches*x/length
    dark = np.zeros((n, m))
    for at, off, r in knots:
        dx = (x-at+length/2) % length-length/2
        dy = (np.arange(n)[:, None]+.5)/n*width-off
        d = np.hypot(dx/1.35, dy)
        phase = phase+np.exp(-(d/(2.4*r))**2)*r/spacing*np.tanh(dy/(.45*r))*1.1
        dark = np.maximum(dark, np.clip((1.12*r-d)/(.25*r), 0, 1)*(.8+.2*np.cos(d/r*7)))
        dark = np.maximum(dark, .45*np.exp(-(dx/(5*r))**2-(dy/(1.1*r))**2))
    return phase+noise, dark


def wood():
    """Both halves are read as strips: a lamella or a board takes one of the
    strips of softwood, a sheet of veneer the whole upper half."""
    n, m = WIDE//2, WIDE
    f = Field(n, m)
    phase, dark = np.zeros((n, m)), np.zeros((n, m))
    warp = f.streaks(2.2, 5)*.30+f.streaks(8, 14)*.05
    # Eight lamellas of 4 cm, then two boards of 16 cm. Some are cut across the
    # rings and show lines, some along them and show arches.
    layout = [(32*k, 32, .04) for k in range(8)]+[(256, 128, .16), (384, 128, .16)]
    style = [(0, -.10, .0046), (6, .018, .0052), (0, .16, .0058), (-9, .030, .0050), (1, -.05, .0042), (4, .008, .0060),
             (0, .22, .0050), (-3, -.02, .0048), (8, .075, .0068), (-5, .11, .0075)]
    spots = [[(1.9, .021, .0045)], [(.55, .012, .007)], [], [(2.6, .028, .005), (2.75, .010, .003)], [], [(1.35, .020, .009)],
             [(.2, .03, .003)], [(2.2, .018, .006)], [(.8, .040, .012), (2.35, .118, .009)], [(1.6, .070, .014)]]
    strip = np.zeros((n, m))
    for (at, rows, width), (arches, pith, spacing), knots in zip(layout, style, spots):
        part = slice(at, at+rows)
        phase[part], dark[part] = board(rows, m, 3.2, width, arches, pith, spacing, knots, warp[part])
        strip[part] = rng.normal(0, .3)
    late = rings(phase)*np.clip(.75+.28*f.streaks(3, 20), .2, 1.4)
    fibre, broad = f.streaks(12, 200), f.streaks(2.2, 9)
    fleck = np.clip(f.streaks(110, 190)-3.0, 0, 1)*2+np.clip(f.streaks(60, 200)-3.1, 0, 1)*1.6
    shade = -1.15*late+.20*fibre+.24*broad+strip-3.4*dark-1.9*fleck
    along, across = slopes(-.00005*late+.00002*fibre-.0003*dark, (3.2, .64))
    fir = pack(shade, along, across, -.5*late+.35*fibre+1.8*dark+.4*broad, .14)

    # Four leaves of 15 cm cut one after the other from the same log: the arches
    # hardly change from one to the next.
    leaf = np.floor(f.y*4)
    t = (f.y*4 % 1-.5)*.15+.010*np.sin(2*np.pi*f.x+leaf*.35)
    turn = f.x+.022*leaf+.04*np.sin(2*np.pi*f.x+.6)
    drift = f.streaks(1.6, 1.4)*.30+f.streaks(5, 9)*.05
    phase = np.sqrt(t*t+(.013+.004*np.sin(2*np.pi*f.x+2))**2)/.0068+5*turn+drift
    late = rings(phase)*np.clip(.85+.25*f.streaks(2, 8), .3, 1.4)
    pore = np.clip(f.streaks(46, 210)-1.25, 0, 1.6)*(.35+.65*(1-rings(phase+.45)))
    ray = np.clip(f.streaks(70, 90)-2.2, 0, 1)
    flame = f.streaks(1.6, 3.5)
    seam = np.clip(1.2-abs((f.y*4+.5) % 1-.5)*n/4, 0, 1)
    tone = np.array([.25, -.3, .45, -.2])[leaf.astype(int)]
    shade = -1.0*late+.16*f.streaks(10, 220)-.55*pore+.22*flame+.35*ray+tone-1.1*seam
    along, across = slopes(-.00003*pore, (2.4, .6))
    maple = pack(shade, along, across, -.35*late+.5*pore+.3*f.streaks(9, 180)+.35*flame+.8*seam, .14)
    return np.vstack((fir, maple))


# Fine tiles --------------------------------------------------------------------
# The paving slabs with sparse dark chips, in pixels of the scan, upright
CHIPS = [(20+341*c, 20+341*(5-r), 321+341*c, 321+341*(5-r)) for r, c in ((0, 0), (0, 1), (0, 4), (1, 2), (2, 0), (2, 4), (3, 1), (3, 5), (4, 2), (4, 4), (5, 0), (5, 2))]


def gypsum():           # .5 m of rolled paint: the stipple of the nap, and laps
    f = Field(FINE, FINE)
    nap = f.band(55, 125)
    drops = np.tanh(nap*1.1)+.45*f.band(18, 45)
    lap = f.shaped(np.exp(-.5*((f.fx/5)**2+(f.fy/1.3)**2)))
    along, across = slopes(drops*.00004, (.5, .5))
    return pack(.8*drops+.16*lap+.22*f.clouds(1.4, 3, 30), along, across, .8*nap+.35*lap+.35*f.clouds(1.4, 1, 20))


def cloth():            # .16 m, 64 threads each way, three tones of yarn with slubs
    n = 64
    f = Field(FINE, FINE)
    u, v = f.x*n, f.y*n
    over = (np.floor(u)+np.floor(v)) % 2 > 0
    lift = lambda a, b: np.sin(np.pi*(a % 1))**.6*(.55+.45*np.cos(np.pi*(b % 1-.5)))
    height = np.where(over, lift(u, v), lift(v, u))
    tones = rng.choice([-1.1, -.2, .8], (2, n), p=[.3, .4, .3])
    slub = np.stack([ndimage.zoom(ndimage.gaussian_filter1d(rng.normal(size=(n, n)), 3, axis=1, mode='wrap'), FINE/n, order=0) for _ in (0, 1)])
    slub /= slub.std()
    yarn = np.where(over, tones[0][np.floor(u).astype(int)]+.8*slub[0].T, tones[1][np.floor(v).astype(int)]+.8*slub[1])
    along, across = slopes(height*.0004, (.16, .16))
    return pack(1.0*unit(height)+.75*yarn+.3*f.band(2, 8), along, across, .5*yarn+f.band(60, 200))


def carpet():           # .5 m of loop pile, tufts of 5 mm in rows, yarns of several tones
    n = 100
    f = Field(FINE, FINE)
    wob = f.band(4, 20)*.12
    u, v = f.x*n+wob, f.y*n+np.roll(wob, 77, 0)
    odd = np.floor(v) % 2*.5
    a, b = np.floor(u+odd).astype(int) % n, np.floor(v).astype(int) % n
    dome = np.sqrt(np.clip(1-((u+odd) % 1-.5)**2*3.6-(v % 1-.5)**2*3.6, 0, 1))
    tone = rng.choice([-1.3, -.4, .3, 1.2], (n, n), p=[.2, .3, .35, .15])
    # A yarn keeps its tone for a few loops, so rows stay legible from afar
    for k in range(1, n):
        keep = rng.random(n) < .62
        tone[keep, k] = tone[keep, k-1]
    tuft = tone[b, a]+.35*rng.normal(size=(n, n))[b, a]
    along, across = slopes(dome*.0011, (.5, .5))
    return pack(1.1*unit(dome)+.8*tuft+.35*f.band(2, 9), along, across, -.6*unit(dome)+.5*tuft)


def chips():            # .5 m of ground stone in cement, for block, terrazzo and stone
    p = scatter(scan('Garden/concrete_pavement_02', 'Diffuse.jpg', 'nor_gl.jpg', 'Rough.jpg'), FINE, CHIPS, 210, 36)
    f = Field(FINE, FINE)
    return pack(p[..., 0]/p[..., 0].std()+.25*f.clouds(1.3, 2, 30), p[..., 1], p[..., 2], p[..., 3]/p[..., 3].std()+.3*f.clouds(1.3, 2, 30))


def wear():             # 5.3 m
    f = Field(FINE, FINE)
    planes = half(scan('Garden/concrete_wall_007', 'Diffuse.jpg', 'nor_gl.jpg', 'Rough.jpg'), 4)

    def clean(plane):   # without the lines of the form boards
        g = np.fft.fft2(plane)
        g[(abs(f.fx) <= 3) & (abs(f.fy) >= 5)] = 0
        return unit(np.fft.ifft2(g).real, 9)
    stain, patch = clean(planes[..., 0]), clean(planes[..., 3])
    # Scrapes of chair legs in shallow arcs, and short scuffs of heels
    big = 4*FINE
    sheet = Image.new('L', (big, big))
    draw = ImageDraw.Draw(sheet)
    for k in range(260):
        x, y, a = *rng.uniform(0, big, 2), rng.uniform(0, 2*np.pi)
        scuff = k % 3 == 0
        length, bend = (rng.uniform(20, 90), rng.normal(0, .4)) if scuff else (rng.uniform(80, 700)*rng.random(), rng.normal(0, .5))
        shade, width = int(rng.uniform(40, 190)), int(rng.integers(5, 12) if scuff else rng.integers(1, 4))
        points = [(x+length*t*np.cos(a+bend*t), y+length*t*np.sin(a+bend*t)) for t in np.linspace(0, 1, 14)]
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                draw.line([(p+i*big, q+j*big) for p, q in points], fill=shade, width=width)
    sheet = sheet.filter(ImageFilter.GaussianBlur(1.6)).resize((FINE, FINE), Image.BOX)
    scratch = np.asarray(sheet, 'f4')/255*np.clip(.75+.35*f.band(2, 9), .1, 1.4)
    dust = f.clouds(1.55)
    return np.stack((.5+.26*np.tanh(stain/1.6), .5+.26*np.tanh(patch/1.6), scratch*1.3, .5+.17*dust), -1).clip(0, 1)


def sheet(tiles, side):
    """Rows of tiles, four grey planes across"""
    rows = []
    for t in tiles:
        grey = [Image.fromarray(np.rint(t[..., c]*255).astype('u1')) for c in range(4)]
        if side != len(t):  # wrapped before the filter, so that the tile stays periodic
            wide = [Image.fromarray(np.pad(np.asarray(g), 64, 'wrap')) for g in grey]
            grey = [g.resize((side, side), Image.LANCZOS, (64, 64, 64+len(t), 64+len(t))) for g in wide]
        rows.append(np.hstack([np.asarray(g) for g in grey]))
    return Image.fromarray(np.vstack(rows))


if __name__ == '__main__':
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]/'public/rooms'
    sets = {'skins': [concrete(), floor(), wood()], 'skins-fine': [gypsum(), cloth(), carpet(), wear(), chips()]}
    total = 0
    for name, tiles in sets.items():
        full = len(tiles[0])
        for side, tail, quality in ((full, '', 46), (PHONE[full], '-s', 50)):
            path = out/f'{name}{tail}.webp'
            sheet(tiles, side).save(path, 'WEBP', quality=quality, method=6)
            size = path.stat().st_size
            print(path.name, len(tiles), 'x', side, size, 'bytes,', round(len(tiles)*side*side*4*4/3/2**20, 1), 'MB on the GPU')
            total += size
    print('together', total)
    if len(sys.argv) > 2:
        tiles = sets['skins']+[np.tile(t, (2, 2, 1)) for t in sets['skins-fine']]
        Image.fromarray(np.vstack([np.hstack([np.rint(t[..., c]*255).astype('u1') for c in (0, 1, 3)]) for t in tiles])).save(sys.argv[2])
