"""The inventory: which corner of public/props belongs to which piece and group.

    drape (group 1), mass (group 0)   loose: every corner follows the ground below it
    stand                             the whole group moves by one number
    set, building                     stay, unless a decision gives a number"""
from common import *
from codec import Tile


class Things:
    def __init__(self, split=None):
        T = json.loads((THINGS/'things.json').read_text(encoding='utf8'))
        self.files = {f['path']: f for f in T['files']}
        self.groups = T['groups']
        self.carrier = np.frombuffer(gzip.open(THINGS/'piece-carrier.bin.gz').read(), '<u2').astype('i4')
        self.whole = {}
        self.pieces, self.to = split if split else (np.empty(0, 'i8'), np.empty(0, 'i4'))     # pieces with another group than in the files

    def _read(self, name, kind, f, at):
        if at in f:
            with open(THINGS/name, 'rb') as file:
                file.seek(f[at][0])
                return np.frombuffer(gzip.decompress(file.read(f[at][1])), kind)
        if name not in self.whole:
            self.whole[name] = np.frombuffer(gzip.open(THINGS/name).read(), kind)
        return self.whole[name][f['first']:f['first']+f['corners']]

    def of(self, path):
        """group, piece and carrier (the set a loose piece lies on; 0: the ground; 65535: stays) of every corner"""
        f = self.files[path]
        g = self._read('corner-group.bin.gz', '<u2', f, 'group_at').astype('i4')
        p = self._read('corner-piece.bin.gz', '<u4', f, 'piece_at').astype('i8')
        if len(self.pieces):
            i = np.minimum(np.searchsorted(self.pieces, p), len(self.pieces)-1)
            g = np.where(self.pieces[i] == p, self.to[i], g)
        return g, p, self.carrier[p]


class Rows:
    """What carries every row of a file of plants, beds, floors under roofs or barriers: 0 or 1 the ground, a group,
    65535 a building (stays). None: not listed"""

    def __init__(self):
        p = THINGS/'rows.json'
        self.at = {r['path']: (r['at'], r['rows']) for r in json.loads(p.read_text(encoding='utf8'))} if p.exists() else {}

    def of(self, path):
        if path not in self.at:
            return None
        (first, size), n = self.at[path]
        with open(THINGS/'rows-carrier.bin.gz', 'rb') as f:
            f.seek(first)
            a = np.frombuffer(gzip.decompress(f.read(size)), '<u2').astype('i4')
        assert len(a) == n, path
        return a


def raster(tile, g):
    """Points of the rigid groups of one file at 0.1 m cells: group, column, row, lowest, highest"""
    tri = tile.index[g[tile.index[:, 0]] > 1]
    if not len(tri):
        return np.empty((0, 5))
    p, i = spread(tile.xyz[tri])
    return merge(np.c_[g[tri[i, 0]], np.floor(p[:, 0]*10), np.floor(p[:, 2]*10), p[:, 1], p[:, 1]])


def merge(R):
    """One row per group and cell"""
    if not len(R):
        return R
    key = (R[:, 0].astype('i8') << 36)+((R[:, 1].astype('i8')+2**17) << 18)+R[:, 2].astype('i8')+2**17
    o = np.argsort(key, kind='stable')
    s = np.flatnonzero(np.r_[True, key[o][1:] != key[o][:-1]])
    return np.c_[R[o[s], :3], np.minimum.reduceat(R[o, 3], s), np.maximum.reduceat(R[o, 4], s)]


FOOT = [('g', '<i4'), ('i', '<i4'), ('j', '<i4'), ('t', '<u4'), ('w', '<f4', 3)]


def on_ground(R, shown):
    """The rows of raster() that stand on the ground, with the shown triangle below each: FOOT"""
    from cache import tile_box
    x, z = (R[:, 1]+.5)/10, (R[:, 2]+.5)/10
    out = [np.empty(0, FOOT)]
    t = np.floor(x/TILE).astype(int)*10000+np.floor(z/TILE).astype(int)
    for q in np.unique(t):
        m = np.flatnonzero(t == q)
        id, tri = shown.near([x[m].min(), z[m].min(), x[m].max(), z[m].max()], .5)
        if not len(id):
            continue
        k, w = Below(tri).hit(x[m], z[m])
        y = (tri[k, :, 1]*w).sum(1)
        ok = (k >= 0) & (R[m, 3]-y < .35) & (R[m, 4]-y > -.6)
        a = np.zeros(int(ok.sum()), FOOT)
        a['g'], a['i'], a['j'] = R[m[ok], 0], R[m[ok], 1], R[m[ok], 2]
        a['t'], a['w'] = id[k[ok]], w[ok]
        out.append(a)
    out = np.concatenate(out)
    return out[np.lexsort((out['j'], out['i'], out['g']))]
