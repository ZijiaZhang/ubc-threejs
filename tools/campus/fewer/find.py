"""Which triangles of the tiles are planting, and of which object of the export.

Numbers of corners and triangles change with every tool that takes something out of the tiles, so nothing is
looked up by number. learn() goes once over a state of the tiles that the inventory of tools/ground25 still
fits and keeps a number for every triangle of a plant, made from its three places and its colour. Any later
state is asked with these numbers: what is not found is not ours and stays as it is."""
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
import re
import sys

from street import *           # noqa: F401,F403
import numpy as np

# Materials of the export that are leaves, stems, flowers, twigs, fallen leaves, needles, bark.
LEAFY = re.compile(r"leaf|leaves|hedge|flower|grass|evergreen|foliage|sprays?|salal|fern|ivy|sedge|shrub|groundcover|laurel|plant |growth|bloom|petal|stem|twig|"
                   r"wetland|creeper|rhodo|privet|yew|dogwood|sedum|moss|meadow|green|olive|boxwood|barberry|frond|tips|vine|reed|rush|shoots?|\bbud|garden \d|"
                   r"woodland|mahonia|cedar|heather|lavender|inner branches|underside|\bwax|\bacid|sward|fescue|petals|branch|"
                   r"^(Flaked bark and windfall|Seed stalks|Cane|Pink|Lane bamboo.*|Root bark|Cattail spikes|Fallen oak.*|Ornamental bark|Dark bark|Tree bark|Potting bark|Damp bark|Bark|Soft pink|Rose red)$", re.I)
# What these words also mean: timber, paint, metal, glass, rope, water.
OTHER = re.compile(r"\bcedar(?! (green|heart|spray|tip))|\bfir\b|brushed|nest brush|bike green|bin green|bottle green|blue-green|green (cart|chair|enamel|frit)|greenpatina|leaf green|"
                   r"map green|route green|pale green|cargo|fire clay|fired|reeded|rope|^spray$|water spray|olive water|olive green|fern acrylic|table underside|lichen|^green$|^moss|"
                   r"moss joints|shrub earth|leaf bed|court moss", re.I)
# Objects where a plant colour is paint or lettering, and moving water.
NEVER = re.compile(r"Outer truss|Drive fixtures|Street lettering|Standards and signs|Buck Fountain \| (spray|nozzles)|Paired blades|East window display|"
                   r"^Road markings|Wheeled carts|Cedar seat boards|Sorting station|Pay station|painted hydrant|Doorsteps", re.I)
# Objects where the colour of cedar or lichen is the wood or the leaf of a plant.
WOOD = re.compile(r"branch structure|twigwork|· stems|Shrub stems|Trunks and forked|hedge · wood|apple rows|cedar hedge|fixtures and planting|flowering runners|"
                  r"Climbing vines|Low planting and border|red maples|fir branches|low branching tree|Tulip leaf litter|planted slopes", re.I)
BOXES = re.compile(r"^Planters \| ")


class Export:
    """names, materials and triangles of the objects of the last export (props-cache)"""

    def __init__(self, folder):
        self.folder = Path(folder)
        s = json.loads((self.folder/'site.json').read_text(encoding='utf8'))
        sys.path.insert(0, str(TOOLS/'campus'))
        import pack_props as K
        self.objects = s['objects']
        self.names = [o[0] for o in self.objects]
        self.materials = [m[0].split(' | ')[-1] for m in s['materials']]
        self.swatch = np.array([K.swatch(m) for m in s['materials']], 'u1')
        self.leafy = np.array([bool(LEAFY.search(m)) and not OTHER.search(m) for m in self.materials])
        self.wood = np.array([bool(re.search(r'^((fallen |old )?cedar( shade)?|fir|lichen|moss|smoke)$', m, re.I)) for m in self.materials])
        self.at, o = [], 0
        for n, v, c, t in self.objects:
            self.at.append(o)
            o += v*(15 if t else 12)+c*23
        self.bytes = np.memmap(self.folder/'site.raw', 'u1', 'r')

    def inks(self, k):
        """colours of the plant materials of an object"""
        name, v, c, tinted = self.objects[k]
        if not c or NEVER.search(name):
            return np.zeros(0, 'u4'), 0
        o = self.at[k]
        ids = np.frombuffer(self.bytes[o+12*v+21*c:o+12*v+23*c].tobytes(), '<u2')
        col = self.swatch[ids].copy()
        if tinted:
            f = np.frombuffer(self.bytes[o+12*v:o+12*v+12*c].tobytes(), '<i4').reshape(-1, 3)
            own = np.frombuffer(self.bytes[o+12*v+23*c:o+15*v+23*c].tobytes(), 'u1').reshape(-1, 3)
            u = col[:, 3] == 9 if np.any(col[:, 3] == 9) else np.ones(c, bool)
            col[u, :3] = own[f[u, 0]]
        leafy = np.ones(c, bool) if BOXES.search(name) else (self.leafy | self.wood if WOOD.search(name) else self.leafy)[ids]
        w = ink(col)
        u, i = np.unique(w, return_inverse=True)
        share = np.bincount(i, leafy, len(u))/np.bincount(i, minlength=len(u))
        return u[share > .5], int(leafy.sum())


def _inks(a):
    folder, ks = a
    E = Export(folder)
    return [(k, *E.inks(k)) for k in ks]


_kept = {}


def _file(a):
    path, first, n, at, out, layers = a
    if not _kept:
        full_speed()
        _kept.update(site=Site(layers), object=np.load(out['object']), pair=np.load(out['inks'])['pair'])
    S = _kept['site']
    p, c, _, f = S.tile(path)
    if len(p) != n:
        raise ValueError(f'{path} has {len(p)} corners, the inventory {n}: learn from the tiles it was made for')
    with open(out['pieces'], 'rb') as h:
        h.seek(at[0])
        piece = np.frombuffer(gzip.decompress(h.read(at[1])), '<u4')
    of = _kept['object'][piece[f[:, 0]]].astype('i8')
    w = ink(c[f[:, 0]])
    pair, mine = _kept['pair'], of << 32 | w
    ours = pair[np.minimum(np.searchsorted(pair, mine), len(pair)-1)] == mine
    return keys(p[f[ours]], ink(c[f[ours]])), of[ours].astype('u2')


def learn(layers, inventory, export, work, jobs=4):
    """work/plants.npz: key (sorted) and object of every plant triangle; work/names.json"""
    work, inventory = Path(work), Path(inventory)
    work.mkdir(parents=True, exist_ok=True)
    E = Export(export)
    names = json.loads((inventory/'names.json').read_text(encoding='utf8'))
    if names[:len(E.names)] != E.names:
        raise ValueError('The export and the inventory have other objects')
    n = len(E.names)
    with ProcessPoolExecutor(jobs) as e:
        rows = [r for b in e.map(_inks, [(export, range(i, n, 4*jobs)) for i in range(4*jobs)]) for r in b]
        rows = sorted((r for r in rows if r[2] >= 24), key=lambda r: r[0])
        pair = np.sort(np.concatenate([(np.int64(k) << 32) | u.astype('i8') for k, u, _ in rows]))
        np.savez(work/'inks.npz', pair=pair)
        np.save(work/'object.npy', np.load(inventory/'w/pieces.npz')['object'].astype('i4'))
        out = dict(pieces=str(inventory/'corner-piece.bin.gz'), object=str(work/'object.npy'), inks=str(work/'inks.npz'))
        files = json.loads((inventory/'things.json').read_text(encoding='utf8'))['files']
        parts = list(e.map(_file, [(f['path'], f['first'], f['corners'], f['piece_at'], out, layers) for f in files], chunksize=24))
    key, of = np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts])
    o = np.argsort(key, kind='stable')
    np.save(work/'key.npy', key[o])
    np.save(work/'of.npy', of[o])
    (work/'names.json').write_text(json.dumps({k: names[k] for k, *_ in rows}, ensure_ascii=False), encoding='utf8')
    return key[o], of[o], {k: names[k] for k, *_ in rows}


class Plants:
    def __init__(self, work):
        work = Path(work)
        self.key, self.of = np.load(work/'key.npy', mmap_mode='r'), np.load(work/'of.npy', mmap_mode='r')
        self.names = {int(k): v for k, v in json.loads((work/'names.json').read_text(encoding='utf8')).items()}
        self.boxes = {k for k, v in self.names.items() if BOXES.search(v)}

    def ask(self, p, c):
        """object of every triangle, -1 for what is no planting; p (n,3,3) steps, c (n,3,4)"""
        k = keys(p, ink(c))
        i = np.searchsorted(self.key, k)
        i[i == len(self.key)] = 0
        return np.where(self.key[i] == k, self.of[i].astype('i4'), -1)


if __name__ == '__main__':
    import argparse
    import time
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('layers', help='folders like public/, the first that has a file wins, ; between them')
    a.add_argument('inventory')
    a.add_argument('export')
    a.add_argument('work')
    a = a.parse_args()
    t = time.time()
    key, of, names = learn(a.layers, a.inventory, a.export, a.work)
    print(len(names), 'objects,', len(key), 'triangles,', len(np.unique(key)), 'different,', round(time.time()-t), 's')
