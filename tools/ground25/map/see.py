"""Pictures of heights for a look by eye.  see.py out.png name[,name] x0 z0 x1 z1 [scale]
names: any array of w/ or: change, wanted, shade0, shade1, shade25, shade16, surf25, kind, why, d25 (survey - page), slope0, slope1, slope25"""
from base import *
from PIL import Image, ImageDraw, ImageFont

FONT = ImageFont.truetype('arial.ttf', 12)
STOPS = [(-1.5, (8, 29, 120)), (-.5, (44, 100, 190)), (-.25, (105, 170, 220)), (-.1, (190, 220, 240)), (-.03, (250, 250, 250)), (.03, (250, 250, 250)),
         (.1, (253, 219, 199)), (.25, (244, 165, 130)), (.5, (214, 96, 77)), (1.5, (103, 0, 31))]
TINT = np.zeros((256, 3), 'u1')+140
for ks, c in ((ROAD, (105, 105, 120)), (WALK, (215, 185, 165)), (LAWN, (120, 175, 95)), (BED, (150, 115, 75)), (WOOD, (60, 105, 60)), (WATER, (70, 120, 220)), ([254], (30, 30, 30))):
    TINT[ks] = c
CODE = np.array([(245, 245, 245), (90, 90, 90), (190, 190, 190), (0, 0, 0), (0, 90, 255), (255, 150, 0), (170, 120, 220), (120, 60, 160), (0, 160, 160), (200, 200, 0),
                 (60, 170, 255), (40, 40, 40), (230, 0, 0), (255, 0, 200), (210, 235, 210)]+[(255, 0, 0)]*241, 'u1')


def div(d, k=1.):
    v = [s[0]*k for s in STOPS]
    o = np.stack([np.interp(np.nan_to_num(d), v, [s[1][c] for s in STOPS]) for c in range(3)], -1).astype('u1')
    o[~np.isfinite(d)] = 150
    return o


def shade(h, tint=None, k=3.):
    f = np.where(np.isfinite(h), h, np.nanmedian(h) if np.isfinite(h).any() else 0)
    a, b = np.gradient(f, S)
    n = 1/np.sqrt(1+(a*k)**2+(b*k)**2)
    v = np.clip((.5*b*k+.5*a*k+.75)*n, 0, 1)[..., None]
    c = np.full(h.shape+(3,), 235.) if tint is None else tint.astype('f8')
    o = (c*(.25+.95*v)).clip(0, 255).astype('u1')
    o[~np.isfinite(h)] = 40
    return o


def layer(n, w):
    g = lambda q: read(q, w)
    def out(q):
        a = np.load(OUT/(q+'.npy'), mmap_mode='r')[w]
        return np.array(a, 'f4' if a.dtype.kind == 'f' else a.dtype)
    tint = lambda: TINT[g('kind')]
    slope = lambda h: np.stack([np.clip(np.hypot(*np.gradient(nd.gaussian_filter(np.nan_to_num(h, nan=0), .8), S))*255/.8, 0, 255).astype('u1')]*3, -1)
    f = dict(change=lambda: div(out('change')), wanted=lambda: div(g('wanted')), d25=lambda: div(g('g25')+g('lift')-g('stand')), d16=lambda: div(g('g16')+g('lift16')-g('stand')),
             shade0=lambda: shade(g('stand'), tint()), mod=lambda: shade(g('mod'), tint()), shade1=lambda: shade(g('mod')+out('change')+g('rs'), tint()), shadew=lambda: shade(g('mod')+g('wanted')+g('rs'), tint()),
             shade25=lambda: shade(g('g25')), shade16=lambda: shade(g('g16')), surf25=lambda: shade(g('s25')), surf16=lambda: shade(g('s16')), kind=tint,
             why=lambda: CODE[out('reason')], why0=lambda: CODE[g('why0')], works=lambda: CODE[g('works').astype('u1')*5], d2516=lambda: div(g('g25')+g('lift')-g('g16')-g('lift16')),
             slope0=lambda: slope(g('mod')), slope1=lambda: slope(g('mod')+out('change')), slope25=lambda: slope(g('g25')))
    return f[n]()


def picture(name, box, scale=2, marks=()):
    w = window(*box)
    a = Image.fromarray(layer(name, w))
    a = a.resize((int(a.width*scale), int(a.height*scale)), 0 if scale >= 1 else Image.BOX)
    d = ImageDraw.Draw(a)
    bid = read('bid', w) > 0
    if scale >= 1:
        e = bid & ~nd.binary_erosion(bid)
        j, i = np.nonzero(e)
        for y, x in zip(j, i):
            d.rectangle([x*scale, y*scale, x*scale+scale-1, y*scale+scale-1], fill=(0, 0, 0))
    q = scale/S
    x0, z0 = X0+w[1].start*S, Z0+w[0].start*S
    span = max(box[2]-box[0], box[3]-box[1])
    step = next(s for s in (5, 10, 20, 50, 100, 200, 500) if span/s < 14)
    for x in range(int(np.ceil(x0/step)*step), int(box[2])+1, step):
        d.line([((x-x0)*q, 0), ((x-x0)*q, 5)], fill=(255, 0, 0))
        d.text(((x-x0)*q+3, 6), f'x {x}', fill=(200, 0, 0), font=FONT)
    for z in range(int(np.ceil(z0/step)*step), int(box[3])+1, step):
        d.line([(0, (z-z0)*q), (5, (z-z0)*q)], fill=(255, 0, 0))
        d.text((9, (z-z0)*q-6), f'z {z}', fill=(200, 0, 0), font=FONT)
    for x, z, t in marks:
        d.ellipse([(x-x0)*q-3, (z-z0)*q-3, (x-x0)*q+3, (z-z0)*q+3], outline=(255, 0, 255))
        d.text(((x-x0)*q+5, (z-z0)*q-6), t, fill=(255, 0, 255), font=FONT)
    d.text((40, a.height-15), name, fill=(200, 0, 200), font=FONT)
    return a


def sheet(names, box, scale=2, cols=None, marks=()):
    P = [picture(n, box, scale, marks) for n in names]
    c = cols or min(len(P), 3)
    r = -(-len(P)//c)
    im = Image.new('RGB', (c*(P[0].width+4), r*(P[0].height+4)))
    for i, p in enumerate(P):
        im.paste(p, ((i % c)*(P[0].width+4), (i//c)*(P[0].height+4)))
    return im


def contact(places, names=('shade25', 'surf25', 'd2516', 'change'), half=22, scale=1.8, groups=3):
    "many places at once: a row of small pictures for each (number, x, z, text)"
    q = int(half*2/S*scale)+2
    r = -(-len(places)//groups)
    im = Image.new('RGB', (groups*(len(names)*q+10), r*(q+14)), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for n, (t, x, z, text) in enumerate(places):
        a, b = (n//r)*(len(names)*q+10), (n % r)*(q+14)
        d.text((a+2, b), f'{t}  {x:.0f} {z:.0f}  {text}', fill=(0, 0, 0), font=FONT)
        for i, m in enumerate(names):
            p = Image.fromarray(layer(m, window(x-half, z-half, x+half, z+half))).resize((q-2, q-2), 0)
            e = ImageDraw.Draw(p)
            e.ellipse([q/2-4, q/2-4, q/2+4, q/2+4], outline=(255, 0, 255))
            im.paste(p, (a+i*q, b+13))
    return im


if __name__ == '__main__':
    out, names, *n = sys.argv[1:]
    n = [float(v) for v in n]
    sheet(names.split(','), n[:4], *n[4:5]).save(out)
